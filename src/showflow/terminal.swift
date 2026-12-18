import AppKit
import AVFoundation
import Foundation
import ScreenCaptureKit
import CoreGraphics

@available(macOS 15.0, *)
final class Recording: NSObject, SCRecordingOutputDelegate {
    let started = DispatchSemaphore(value: 0)
    let finished = DispatchSemaphore(value: 0)
    func recordingOutputDidStartRecording(_ output: SCRecordingOutput) {
        started.signal()
    }
    func recordingOutputDidFinishRecording(_ output: SCRecordingOutput) {
        finished.signal()
    }
    func recordingOutput(_ output: SCRecordingOutput, didFailWithError error: Error) {
        fail(error.localizedDescription)
    }
}

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

@available(macOS 15.0, *)
@MainActor
func capture() async throws {
    let args = CommandLine.arguments
    guard CGPreflightScreenCaptureAccess() || CGRequestScreenCaptureAccess() else {
        fail("Allow Screen Recording for the launching app in System Settings, then retry.")
    }
    let content = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
    let matches = content.windows.filter {
        $0.owningApplication?.bundleIdentifier == "com.apple.Terminal" &&
        $0.title?.contains(args[1]) == true && $0.windowLayer == 0
    }
    guard matches.count == 1 else { fail("Expected one dedicated Terminal window, found \(matches.count)") }
    let window = matches[0]
    guard let display = content.displays.first(where: { $0.frame.contains(window.frame) }) else {fail("Window outside screen")}
    guard ProcessInfo.processInfo.environment["GITHUB_ACTIONS"] == "true" else { fail("Disposable runner only") }
    let filter = SCContentFilter(display: display, excludingWindows: content.windows.filter { $0.windowID != window.windowID })
    let config = SCStreamConfiguration()
    // Hosted Macs can have a 1x display. Match the source and round up for H.264.
    let scale = CGFloat(filter.pointPixelScale)
    config.width = Int(ceil(window.frame.width * scale / 2)) * 2
    config.height = Int(ceil(window.frame.height * scale / 2)) * 2
    config.sourceRect = window.frame.offsetBy(dx: -display.frame.minX, dy: -display.frame.minY)
    config.ignoreShadowsDisplay = true
    config.showsCursor = false
    config.minimumFrameInterval = CMTime(value: 1, timescale: Int32(args[3])!)
    let stream = SCStream(filter: filter, configuration: config, delegate: nil)
    let options = SCRecordingOutputConfiguration()
    options.outputURL = URL(fileURLWithPath: args[2])
    options.outputFileType = .mp4
    let delegate = Recording()
    let output = SCRecordingOutput(configuration: options, delegate: delegate)
    try stream.addRecordingOutput(output)
    try await stream.startCapture()
    await waitFor(delegate.started)
    FileHandle.standardOutput.write(Data("ready\n".utf8))
    _ = await Task.detached { readLine() }.value
    try await stream.stopCapture()
    await waitFor(delegate.finished)
}

func waitFor(_ semaphore: DispatchSemaphore) async {
    await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
        DispatchQueue.global().async {
            guard semaphore.wait(timeout: .now() + 12) == .success else { fail("Recording timed out") }
            continuation.resume()
        }
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
Task { @MainActor in
    if #available(macOS 15.0, *) {
        do { try await capture(); exit(0) } catch { fail(error.localizedDescription) }
    } else { fail("Apple Terminal recording requires macOS 15 or later") }
}
app.run()
