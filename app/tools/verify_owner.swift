// Native owner verification; no cached approval and no credentials in app data.
import Darwin
import Dispatch
import LocalAuthentication

guard CommandLine.arguments.count == 2 else { exit(EXIT_FAILURE) }
let context = LAContext()
context.touchIDAuthenticationAllowableReuseDuration = 0
guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) else {
    exit(EXIT_FAILURE)
}
context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: CommandLine.arguments[1]) { approved, _ in
    exit(approved ? EXIT_SUCCESS : EXIT_FAILURE)
}
dispatchMain()
