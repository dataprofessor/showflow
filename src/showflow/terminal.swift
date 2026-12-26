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

// ScreenCaptureKit may send no samples for a static desktop. Close the
// video timeline against the host clock, even if the last change was early.
@available(macOS 15.0, *)
final class DisplayWriter: NSObject, SCStreamOutput {
    let queue = DispatchQueue(label: "showflow.display")
    let first = DispatchSemaphore(value: 0)
    let writer: AVAssetWriter
    let input: AVAssetWriterInput
    var start: CMTime?
    var last: CVPixelBuffer?
    var lastTime = CMTime.zero
    let adapter: AVAssetWriterInputPixelBufferAdaptor

    init(url: URL, config: SCStreamConfiguration) throws {
        writer = try AVAssetWriter(outputURL: url, fileType: .mp4)
        input = AVAssetWriterInput(mediaType: .video, outputSettings: [
            AVVideoCodecKey: AVVideoCodecType.h264,
            AVVideoWidthKey: config.width, AVVideoHeightKey: config.height
        ])
        input.expectsMediaDataInRealTime = true
        adapter = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input,
                                                        sourcePixelBufferAttributes: nil)
        super.init()
        guard writer.canAdd(input) else { fail("Unsupported display resolution. Reduce scale.") }
        writer.add(input)
        guard writer.startWriting() else { fail(writer.error?.localizedDescription ?? "Encoder failed") }
        writer.startSession(atSourceTime: .zero)
    }

    func stream(_ stream: SCStream, didOutputSampleBuffer sample: CMSampleBuffer,
                of type: SCStreamOutputType) {
        guard type == .screen, sample.isValid, let image = sample.imageBuffer,
              let info = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: false)
                  as? [[SCStreamFrameInfo: Any]],
              let status = info.first?[.status] as? Int, status == SCFrameStatus.complete.rawValue,
              input.isReadyForMoreMediaData else { return }
        let now = CMClockGetTime(CMClockGetHostTimeClock())
        let time = now - (start ?? now)
        guard adapter.append(image, withPresentationTime: time) else {
            fail(writer.error?.localizedDescription ?? "Cannot write display frame")
        }
        last = image
        lastTime = time
        if start == nil {
            start = now
            first.signal()
        }
    }

    func finish(at stop: CMTime, frame: CMTime) async {
        queue.sync {
            guard let begin = start, let image = last else { fail("Display returned no frames") }
            let end = max(stop - begin, lastTime + frame)
            if end - frame > lastTime && input.isReadyForMoreMediaData {
                guard adapter.append(image, withPresentationTime: end - frame) else {
                    fail("Cannot retain final display frame")
                }
            }
            writer.endSession(atSourceTime: end)
            input.markAsFinished()
        }
        await writer.finishWriting()
        guard writer.status == .completed else { fail(writer.error?.localizedDescription ?? "Display encoding failed") }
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
    let filter: SCContentFilter
    let fullDisplay = args[1] == "--main-display"
    if fullDisplay {
        guard let screen = content.displays.first(where: { $0.displayID == CGMainDisplayID() })
        else { fail("Main display unavailable") }
        filter = SCContentFilter(display: screen, excludingWindows: [])
    } else if args[1] == "--editor" {
        guard let pid = Int32(args[4]) else { fail("Missing editor PID") }
        let matches = content.windows.filter {
            $0.owningApplication?.processID == pid && $0.windowLayer == 0 &&
            $0.title?.contains(args[5]) == true
        }
        guard matches.count == 1 else { fail("Expected one dedicated VS Code window, found \(matches.count)") }
        filter = SCContentFilter(desktopIndependentWindow: matches[0])
    } else {
        let matches = content.windows.filter {
            $0.owningApplication?.bundleIdentifier == "com.apple.Terminal" &&
            $0.title?.contains(args[1]) == true && $0.windowLayer == 0
        }
        guard matches.count == 1 else { fail("Expected one dedicated Terminal window, found \(matches.count)") }
        let window = matches[0]
        filter = SCContentFilter(desktopIndependentWindow: window)
    }
    let config = SCStreamConfiguration()
    // Hosted Macs can have a 1x display. Match the source and round up for H.264.
    let scale = CGFloat(filter.pointPixelScale) * (fullDisplay ? CGFloat(Double(args[4])!) : 1)
    config.width = Int(ceil(filter.contentRect.width * scale / 2)) * 2
    config.height = Int(ceil(filter.contentRect.height * scale / 2)) * 2
    config.ignoreShadowsSingleWindow = !fullDisplay
    config.showsCursor = fullDisplay && args[5] == "1"
    config.minimumFrameInterval = CMTime(value: 1, timescale: Int32(args[3])!)
    if args[2] == "--frames" {
        let output = FileHandle.standardOutput
        output.write(Data("ready\n".utf8))
        while let request = await Task.detached(operation: { readLine() }).value {
            guard request == "F" else { fail("Invalid frame request") }
            let image = try await SCScreenshotManager.captureImage(
                contentFilter: filter, configuration: config)
            guard let frame = NSBitmapImageRep(cgImage: image).representation(
                using: .jpeg, properties: [.compressionFactor: 0.97])
            else { fail("Could not encode Terminal frame") }
            var length = UInt32(frame.count).bigEndian
            output.write(withUnsafeBytes(of: &length) { Data($0) })
            output.write(frame)
        }
        return
    }
    let stream = SCStream(filter: filter, configuration: config, delegate: nil)
    if fullDisplay {
        let sink = try DisplayWriter(url: URL(fileURLWithPath: args[2]), config: config)
        try stream.addStreamOutput(sink, type: .screen, sampleHandlerQueue: sink.queue)
        try await stream.startCapture()
        await waitFor(sink.first)
        FileHandle.standardOutput.write(Data("ready\n".utf8))
        _ = await Task.detached { readLine() }.value
        let end = CMClockGetTime(CMClockGetHostTimeClock())
        try await stream.stopCapture()
        await sink.finish(at: end, frame: config.minimumFrameInterval)
        return
    }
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
