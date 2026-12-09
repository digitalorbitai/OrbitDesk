// Encode numbered JPEG/PNG frames (+ optional WAV) into an Instagram-ready MP4 with AVFoundation.
// No ffmpeg needed: this uses the encoder built into macOS.
//
//   swiftc -O encode.swift -o encode
//   ./encode FRAMES_DIR PREFIX EXT FPS FRAME_COUNT OUT.mp4 [AUDIO.wav]
//   e.g. ./encode frames frame jpg 30 600 reel.mp4 soundtrack.wav
import Foundation
import AVFoundation
import CoreVideo
import CoreGraphics
import ImageIO

let a = CommandLine.arguments
guard a.count >= 7, let fps = Int32(a[4]), let count = Int(a[5]) else {
    print("usage: encode FRAMES_DIR PREFIX EXT FPS FRAME_COUNT OUT.mp4 [AUDIO.wav]"); exit(2)
}
let dir = a[1], prefix = a[2], ext = a[3], outPath = a[6]
let audioPath: String? = a.count > 7 ? a[7] : nil
let W = 1080, H = 1920

try? FileManager.default.removeItem(atPath: outPath)
let writer = try AVAssetWriter(outputURL: URL(fileURLWithPath: outPath), fileType: .mp4)

let vSettings: [String: Any] = [
    AVVideoCodecKey: AVVideoCodecType.h264,
    AVVideoWidthKey: W, AVVideoHeightKey: H,
    AVVideoColorPropertiesKey: [
        AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2,
        AVVideoTransferFunctionKey: AVVideoTransferFunction_ITU_R_709_2,
        AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2,
    ],
    AVVideoCompressionPropertiesKey: [
        AVVideoAverageBitRateKey: 12_000_000,
        AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
        AVVideoMaxKeyFrameIntervalKey: 60,
        AVVideoExpectedSourceFrameRateKey: Int(fps),
    ],
]
let vIn = AVAssetWriterInput(mediaType: .video, outputSettings: vSettings)
vIn.expectsMediaDataInRealTime = false
let adaptor = AVAssetWriterInputPixelBufferAdaptor(
    assetWriterInput: vIn,
    sourcePixelBufferAttributes: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
        kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H,
    ])
writer.add(vIn)

var aIn: AVAssetWriterInput?
var aReader: AVAssetReader?
var aOut: AVAssetReaderTrackOutput?
if let ap = audioPath {
    let asset = AVURLAsset(url: URL(fileURLWithPath: ap))
    guard let track = asset.tracks(withMediaType: .audio).first else { print("no audio track in \(ap)"); exit(3) }
    let r = try AVAssetReader(asset: asset)
    let o = AVAssetReaderTrackOutput(track: track, outputSettings: [
        AVFormatIDKey: kAudioFormatLinearPCM, AVLinearPCMBitDepthKey: 16,
        AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false, AVLinearPCMIsNonInterleaved: false,
    ])
    r.add(o)
    let i = AVAssetWriterInput(mediaType: .audio, outputSettings: [
        AVFormatIDKey: kAudioFormatMPEG4AAC, AVNumberOfChannelsKey: 2,
        AVSampleRateKey: 44100, AVEncoderBitRateKey: 192_000,
    ])
    i.expectsMediaDataInRealTime = false
    writer.add(i)
    aReader = r; aOut = o; aIn = i
}

writer.shouldOptimizeForNetworkUse = true
guard writer.startWriting() else { print("startWriting failed: \(String(describing: writer.error))"); exit(4) }
writer.startSession(atSourceTime: .zero)
aReader?.startReading()

let cs = CGColorSpace(name: CGColorSpace.sRGB)!
func pixelBuffer(_ i: Int) -> CVPixelBuffer? {
    let path = "\(dir)/\(prefix)_\(String(format: "%04d", i)).\(ext)"
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { print("cannot read \(path)"); return nil }
    var pb: CVPixelBuffer?
    guard let pool = adaptor.pixelBufferPool,
          CVPixelBufferPoolCreatePixelBuffer(nil, pool, &pb) == kCVReturnSuccess, let buf = pb else { return nil }
    CVPixelBufferLockBaseAddress(buf, [])
    defer { CVPixelBufferUnlockBaseAddress(buf, []) }
    guard let ctx = CGContext(data: CVPixelBufferGetBaseAddress(buf), width: W, height: H, bitsPerComponent: 8,
                              bytesPerRow: CVPixelBufferGetBytesPerRow(buf), space: cs,
                              bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
    else { return nil }
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: W, height: H))
    return buf
}

let group = DispatchGroup()
var failed = false
var next = 0
group.enter()
vIn.requestMediaDataWhenReady(on: DispatchQueue(label: "video")) {
    while vIn.isReadyForMoreMediaData {
        if next >= count { vIn.markAsFinished(); group.leave(); return }
        guard let buf = pixelBuffer(next) else { failed = true; vIn.markAsFinished(); group.leave(); return }
        if !adaptor.append(buf, withPresentationTime: CMTime(value: CMTimeValue(next), timescale: fps)) {
            print("append failed at frame \(next): \(String(describing: writer.error))"); failed = true
            vIn.markAsFinished(); group.leave(); return
        }
        next += 1
    }
}
if let ai = aIn, let ao = aOut {
    group.enter()
    ai.requestMediaDataWhenReady(on: DispatchQueue(label: "audio")) {
        while ai.isReadyForMoreMediaData {
            if let sb = ao.copyNextSampleBuffer() { ai.append(sb) }
            else { ai.markAsFinished(); group.leave(); return }
        }
    }
}
group.wait()
let fin = DispatchSemaphore(value: 0)
writer.finishWriting { fin.signal() }
fin.wait()
if failed || writer.status != .completed { print("FAILED: \(String(describing: writer.error))"); exit(1) }
print("wrote \(outPath) (\(count) frames at \(fps) fps\(audioPath != nil ? ", with audio" : ", no audio"))")
