import Foundation
import Vision
import AppKit

struct OcrLine: Codable {
    let text: String
    let x: Double
    let y: Double   // top-down 0..1
    let w: Double
    let h: Double
    let greenScore: Double
}

struct OcrResult: Codable {
    let file: String
    let width: Int
    let height: Int
    let lines: [OcrLine]
}

func computeGreenScore(cgImage: CGImage, xNorm: Double, yNormTop: Double, wNorm: Double, hNorm: Double) -> Double {
    let width = cgImage.width
    let height = cgImage.height
    guard let dataProvider = cgImage.dataProvider,
          let data = dataProvider.data,
          let ptr = CFDataGetBytePtr(data) else { return 0.0 }

    let bpp = cgImage.bitsPerPixel / 8
    let bpr = cgImage.bytesPerRow
    guard bpp >= 3 else { return 0.0 }

    let px0 = max(0, Int((xNorm - 0.01) * Double(width)))
    let px1 = min(width - 1, Int((xNorm + wNorm + 0.01) * Double(width)))
    let py0 = max(0, Int((yNormTop - 0.004) * Double(height)))
    let py1 = min(height - 1, Int((yNormTop + hNorm + 0.004) * Double(height)))

    var greenCount = 0
    var total = 0
    let stepX = max(1, (px1 - px0) / 40)
    let stepY = max(1, (py1 - py0) / 10)

    var py = py0
    while py <= py1 {
        var px = px0
        while px <= px1 {
            let offset = py * bpr + px * bpp
            let r = Int(ptr[offset])
            let g = Int(ptr[offset + 1])
            let b = Int(ptr[offset + 2])
            if g > r + 18 && g > b + 15 && g > 100 {
                greenCount += 1
            }
            total += 1
            px += stepX
        }
        py += stepY
    }
    return total > 0 ? Double(greenCount) / Double(total) : 0.0
}

func processImage(path: String) -> OcrResult? {
    guard let nsImg = NSImage(contentsOfFile: path),
          let cgImg = nsImg.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        return nil
    }
    let handler = VNImageRequestHandler(cgImage: cgImg, options: [:])
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = true
    try? handler.perform([req])

    var lines: [OcrLine] = []
    for obs in req.results ?? [] {
        guard let top = obs.topCandidates(1).first else { continue }
        let bb = obs.boundingBox
        // Vision bbox is bottom-left origin; convert to top-down y
        let yTop = 1.0 - bb.origin.y - bb.size.height
        let gScore = computeGreenScore(cgImage: cgImg, xNorm: Double(bb.origin.x), yNormTop: Double(yTop), wNorm: Double(bb.size.width), hNorm: Double(bb.size.height))
        lines.append(OcrLine(
            text: top.string,
            x: Double(bb.origin.x),
            y: Double(yTop),
            w: Double(bb.size.width),
            h: Double(bb.size.height),
            greenScore: gScore
        ))
    }
    lines.sort { ($0.y, $0.x) < ($1.y, $1.x) }
    return OcrResult(file: (path as NSString).lastPathComponent, width: cgImg.width, height: cgImg.height, lines: lines)
}

let args = Array(CommandLine.arguments.dropFirst())
var results: [OcrResult] = []
for p in args {
    if let res = processImage(path: p) {
        results.append(res)
    }
}
let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted]
if let out = try? encoder.encode(results), let s = String(data: out, encoding: .utf8) {
    print(s)
}
