# S Core Lite visual assets

The PNS project history records the geometric S logo in `app/static/favicon.svg`
and the 180 × 180 iOS home-screen icon in `app/static/apple-touch-icon.png`.
Both files match the project originals byte for byte. The PNG is tracked as a
separate asset. No specific conversion process is assumed.

The 69 SVG symbols in `app/static/index.html` use drawing elements from
[lucide-static 0.468.0](https://www.npmjs.com/package/lucide-static/v/0.468.0).
See [the license notices](Lucide.txt) and the [symbol mapping](assets.json).
The clock and clock-4 drawings are identical in this version. Two of the
interface labels also use the same lightbulb drawing.

Run `python3 -B tests/assets.py` to check the brand files and symbol geometry.
To compare with the published package, pass the path to a local copy of
`lucide-static-0.468.0.tgz` as the only argument. The test checks package
integrity and compares element names and attributes in drawing order.
The interface provides its own stroke and fill styles. This comparison covers
the symbol sprite. It excludes inline charts, controls and CSS decorations.
