"""Local Lite overview. Only use indexed metadata and explicit references."""
from collections import Counter, defaultdict, namedtuple
from contextlib import closing
import hashlib
import json
import re
import unicodedata

import memory_access
import projects_registry

ALL, UNASSIGNED = '*', '~'
Node = namedtuple('Node', 'label fields')
ORDER = dict(linked=0, heading=1, mentions=2, file_reference=3)
CODES = re.compile(r'(?<![\w-])(?:CV|GN)-[1-9][0-9]{0,17}(?![\w-])', re.I)
PATH = re.compile(r'(?<![\w./\\-])[\w.-]+(?:/[\w.-]+)*\.(?:py|js|html)(?![\w./\\-])')


def kind(key):
    return {'CV-':'cv', 'GN-':'gn'}.get(key[:3], 'file' if key.startswith('file:') else 'doc')


def describe(nodes, key):
    return dict(id=key, kind=kind(key), title=nodes[key].label if key in nodes else key)


def excerpt(nodes, edge):
    _, line, _, src, dst, _, field = edge
    text = dict(nodes[src].fields).get(field, '').splitlines()
    value = text[line-1] if 0 < line <= len(text) and field not in ('links_json','steps_json') else dst
    return dict(line=line, field=field, text=value[:600], origin=src)


def collect(con):
    nodes, owners, projects = {}, {}, {}
    rows, files, references = [], [], []
    registry = projects_registry.registry_path()
    if registry.is_file() and not registry.is_symlink():
        for item in json.loads(registry.read_text(encoding='utf-8')).get('projects', []):
            pid = item.get('id', '')
            if re.fullmatch(r'[\w.-]{1,80}', pid, re.ASCII):
                projects[pid] = item.get('ten') or pid

    def add(key, project, title, fields):
        owner = project if re.fullmatch(r'[\w.-]{1,80}', project, re.ASCII) else UNASSIGNED
        if owner != UNASSIGNED:
            projects.setdefault(owner, owner)
        owners[key] = owner
        nodes[key] = Node(title, tuple(fields))
        for field, text in fields:
            if field == 'links_json':
                try:
                    links = json.loads(text)
                except ValueError:
                    links = []
                for link in links if isinstance(links, list) else []:
                    target = link.get('target', '') if isinstance(link, dict) else link
                    if isinstance(target, str) and target:
                        references.append((key, target))
            for line, value in enumerate(text.splitlines(), 1):
                relation = 'linked' if field == 'links_json' else 'mentions'
                for code in set(CODES.findall(value)):
                    rows.append((key, code.upper(), relation, field, line))
                if key.startswith('CV-'):
                    for path in set(PATH.findall(value)):
                        if len(path) > 240 or any(p.startswith('.') for p in path.split('/')):
                            continue
                        dst = 'file:' + owner + '/' + path
                        owners[dst] = owner
                        files.append((key, dst, 'file_reference', field, line))

    for row in con.execute("""SELECT id, project, title, goal, description, handoff, steps_json, links_json
                              FROM tasks WHERE deleted_at='' AND archived=0"""):
        add('CV-'+str(row['id']), row['project'], row['title'],
            [(f, row[f]) for f in row.keys() if f not in ('id','project')])
    for number, project, content, links in con.execute("""
            SELECT n.number, m.project, m.content, m.links_json FROM memory_entries m
            JOIN memory_numbers n ON n.entry_id=m.id
            WHERE m.status='chinh_thuc' AND m.visibility='chung'"""):
        add('GN-'+str(number), project, '', [('content',content),('links_json',links)])
    docs, targets = {}, {}
    for uid, name, description, path in con.execute("""
            SELECT id,name,description,content_file FROM items WHERE status='active' AND type IN ('Project','Skill')"""):
        parts = path.replace('\\','/').split('/')
        owner = next((p for p in parts if p in projects), '')
        key = docs[uid] = 'doc:'+uid
        for target in (uid, 'item:'+uid, key, path):
            if target:
                targets[target] = key
        add(key, owner, name, [('title',name),('description',description)])
    for src, target in references:
        if target in targets:
            rows.append((src, targets[target], 'linked', 'links', 0))
    for a,b in con.execute('SELECT source_id,target_id FROM item_links'):
        if a in docs and b in docs:
            rows.append((docs[a],docs[b],'linked','links',0))
    return nodes, owners, projects, rows, files


def clusters(hits, adj, owners, offset, page, max_edges, kind):
    sizes = Counter(owners[k] for k in hits)
    parts = defaultdict(Counter)
    for k in hits:
        parts[owners[k]][kind(k)] += 1
    order = sorted(sizes, key=lambda owner: (-sizes[owner], owner))
    if offset and offset >= len(order):
        return None
    visible = order[offset:offset+page]
    selected = set(hits)
    between, inside = Counter(), Counter()
    for key in hits:
        a = owners[key]
        for other in adj[key]:
            if other <= key or other not in selected:
                continue
            b = owners[other]
            if a == b:
                inside[a] += 1
            else:
                between[tuple(sorted((a, b)))] += 1
    pairs = [(a,b,n) for (a,b),n in between.most_common() if a in visible and b in visible]
    return dict(clustered=True, clusterTotal=len(order), total=len(hits), pageSize=page,
                clipped=len(pairs)>max_edges,
                nodes=[dict(id=k, kind='cluster', count=sizes[k], internal=inside[k], parts=dict(parts[k])) for k in visible],
                edges=[dict(src=a, dst=b, count=n) for a,b,n in pairs[:max_edges]])
KINDS = ('cv', 'gn', 'doc', 'file')
PAGE = 48
MAX_EDGES = 144


def fold(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value.casefold().replace('đ', 'd'))
                   if not unicodedata.combining(c))


def graph(nodes, rows, files):
    """Only readable endpoints can influence grouping, degree or paging."""
    best = {}
    for src, dst, rel, field, line in rows:
        if (src == dst or src not in nodes or dst not in nodes or rel not in ORDER
                or rel == 'file_reference' or (field != 'links' and field not in dict(nodes[src].fields))):
            continue
        edge = (ORDER[rel], line, dst, src, dst, rel, field)
        pair = tuple(sorted((src, dst)))
        best[pair] = min(edge, best.get(pair, edge))
    for src, dst, rel, field, line in files:
        if src in nodes:
            best.setdefault((src, dst), (ORDER[rel], line, dst, src, dst, rel, field))
    adj = {k:{} for k in nodes}
    for edge in sorted(best.values()):
        src, dst = edge[3:5]
        adj[src][dst] = edge
        adj.setdefault(dst, {})[src] = edge
    return adj


def grouped(keys, adj):
    # Interleave hubs of each kind with their direct neighbours, then isolated items.
    pools = defaultdict(list)
    def rank(k):
        return (-len(adj[k]), -int(k[3:]) if kind(k) in ('cv', 'gn') else 0, k)
    for key in sorted(keys, key=rank):
        pools[kind(key)].append(key)
    remaining = set(keys)
    for i in range(max(map(len, pools.values()), default=0)):
        for group in KINDS:
            if i >= len(pools[group]):
                continue
            head = pools[group][i]
            if head not in remaining:
                continue
            remaining.remove(head)
            yield head
            count = 0
            for other in adj[head]:
                if other in remaining:
                    remaining.remove(other)
                    yield other
                    count += 1
                    if count == 4:
                        break


def select(nodes, adj, args, owners=None):
    focus = args.get('focus', '')
    groups = args.get('kinds', KINDS)
    q = fold(args.get('q', '').strip())
    offset = args.get('offset', 0)
    if focus and focus not in adj:
        return None
    labels = {k:describe(nodes, k) for k in adj}

    # Work only with public labels and paths, even when filtering by text.
    def visible_path(key, match):
        prefix = 'file:' + (owners[key]+'/' if owners is not None else '')
        return prefix + match.group() in adj

    def safe(text, key):
        return (all(c.upper() in nodes for c in CODES.findall(text))
                and all(visible_path(key, m) for m in PATH.finditer(text)))

    for k, label in labels.items():
        if owners is not None:
            label['owner'] = owners[k]
            if label['kind'] == 'file':
                label['title'] = k.split('/', 1)[1]
        if label['kind'] == 'cv' and label['title'] != k:
            # caption() already suppresses references to unreadable IDs. Mask unverified
            # paths before truncation so neither the label nor the search key leaks a prefix.
            title = PATH.sub(lambda m: m.group() if visible_path(k, m) else '…', nodes[k].label)
            title = re.sub(r'…(?:[ ,;+]+…)+', '…', title)
            label['title'] = title[:180] if any(c.isalnum() for c in title) else k
        if label['kind'] != 'file' and not safe(label['title'], k):
            label['title'] = k if label['kind'] in ('gn','cv') else ''
        if label['kind'] == 'gn':
            text = dict(nodes[k].fields).get('content', '')
            if safe(text, k):
                label['title'] = ' '.join(text.split())[:100] or k
    # A project limits the listing, never the readable neighbours of a branch.
    project = args['project']
    scope = adj if project == ALL else [k for k in adj if owners[k] == project]
    pool = adj[focus] if focus else scope
    matches = [k for k in pool if not q or q in fold(k+' '+labels[k]['title'])]
    counts = Counter(kind(k) for k in matches)
    stats = dict(scopeTotal=len(scope), counts={g:counts[g] for g in KINDS})
    hits = [k for k in matches if kind(k) in groups]
    if project == ALL and not (focus or q or args.get('items')):
        if 'version' in args:
            return None
        summary = clusters(hits, adj, owners, offset, PAGE, MAX_EDGES, kind)
        return dict(summary, **stats) if summary is not None else None
    if offset and offset >= len(hits):
        return None
    keys = list(grouped(hits, adj))[offset:offset+PAGE]
    if focus:
        keys.insert(0, focus)
    visible = set(keys)
    # Keep the star of the requested branch even in very dense subgraphs.
    edges = []
    seen = set()
    for k in keys:
        for other, edge in adj[k].items():
            if other in visible and edge not in seen:
                edges.append(edge)
                seen.add(edge)
    links = [dict(src=e[3], dst=e[4], relation=e[5]) for e in edges[:MAX_EDGES]]
    result = dict(nodes=[labels[k] for k in keys], edges=links, total=len(hits),
                  clipped=len(edges)>MAX_EDGES, pageSize=PAGE, focus=focus, **stats)
    digest = hashlib.sha256(repr((args['project'], result, edges[:MAX_EDGES])).encode())
    for k in keys:
        if k in nodes:
            digest.update(hashlib.sha256(repr(nodes[k].fields).encode()).digest())
    result['version'] = digest.hexdigest()
    if args.get('version') and args['version'] != result['version']:
        return None
    if 'edge' in args:
        index = args['edge']
        if index >= len(links):
            return None
        result['source'] = excerpt(nodes, edges[index])
        if edges[index][5] == 'file_reference':
            result['source']['text'] = labels[edges[index][4]]['title']
        elif not safe(result['source']['text'], edges[index][3]):
            result['source']['text'] = edges[index][4]
    if 'node' in args:
        k = args['node']
        if k not in visible:
            return None
        if kind(k) == 'file':
            edge = next(iter(adj[k].values()))
            result['source'] = dict(excerpt(nodes, edge), origin=edge[3], text=labels[k]['title'])
        else:
            fields = sorted(nodes[k].fields, key=lambda f: f[0] == 'title')
            for field, text in fields:
                if field in ('links_json', 'steps_json'):
                    continue
                lines = []
                for line, value in enumerate(text.splitlines(), 1):
                    if not safe(value, k) or not value.strip():
                        if lines:
                            break
                        continue
                    if not lines:
                        start = line
                    lines.append(value[:600])
                    if len(lines) >= 5:
                        break
                if lines:
                    result['source'] = dict(field=field, line=start, text='\n'.join(lines)[:600])
                    break
        if 'source' not in result:
            result['source'] = dict(field='title', line=0, text=labels[k]['title'])
    return result


def valid(args):
    if not isinstance(args, dict) or args.keys()-{'project','q','kinds','offset','focus','edge','version','node','cluster','items','countOnly'}:
        return False
    if any(not isinstance(args.get(k,''), str) or len(args.get(k,'')) > n
           for k,n in [('project',80), ('q',100), ('focus',340), ('node',340), ('cluster',80), ('version',64)]):
        return False
    kinds = args.get('kinds', list(KINDS))
    offset = args.get('offset',0)
    if any(type(args.get(key,False)) is not bool for key in ('items','countOnly')):
        return False
    if args.get('countOnly') and set(args) != {'project','countOnly'}:
        return False
    if args.get('cluster') and (args.get('project') != ALL or args.get('focus')):
        return False
    return ((args.get('project') in (ALL, UNASSIGNED) or bool(re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', args.get('project',''))))
            and isinstance(kinds,list) and 1 <= len(kinds) <= 4 and all(k in KINDS for k in kinds)
            and type(offset) is int and 0 <= offset <= 1000000 and offset % PAGE == 0
            and type(args.get('edge',0)) is int and args.get('edge',0) >= 0
            and not ('node' in args and 'edge' in args)
            and (not {'node','edge','version'}.intersection(args)
                 or bool(re.fullmatch('[0-9a-f]{64}', args.get('version','')))))


def respond(server, handler, args):
    if not server.is_local(handler) or not memory_access.is_admin(handler, server):
        return handler.send_json({}, 403)
    if not valid(args):
        return handler.send_json({}, 400)
    with closing(server.connect()) as con:
        con.execute('BEGIN')
        nodes, owners, projects, rows, files = collect(con)
    if args.get('countOnly'):
        return handler.send_json(dict(scopeTotal=len(owners)))
    result = select(nodes, graph(nodes, rows, files), args, owners)
    if result is None:
        return handler.send_json({}, 409)
    result['projects'] = [dict(id=k, title=v) for k,v in projects.items()]
    return handler.send_json(result)
