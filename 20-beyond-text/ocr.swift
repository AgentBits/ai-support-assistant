// Video 20: the Mac's own OCR (Apple's Vision framework, part of macOS: nothing to install), to compare with a model.
//   swift ocr.swift picture.png              one JSON line per piece of text: its words, confidence and box (0..1, y up)
//   swift ocr.swift scan.pdf                 the same for page 1 of a PDF, drawn as a picture first (PDFKit)
//   swift ocr.swift scan.pdf --render p.png  only draw page 1 of the PDF as a PNG (for image embeddings), no OCR
import AppKit
import Foundation
import PDFKit
import Vision

func fail(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(1)
}

let args = CommandLine.arguments
guard args.count >= 2 else { fail("usage: swift ocr.swift <picture or pdf> [--render out.png]") }
let url = URL(fileURLWithPath: args[1])

func pageImage(_ url: URL) -> CGImage {
    guard let doc = PDFDocument(url: url), let page = doc.page(at: 0) else { fail("can't open the PDF") }
    let box = page.bounds(for: .mediaBox)
    let scale: CGFloat = 2.0   // 144 dpi: small text stays readable
    let size = NSSize(width: box.width * scale, height: box.height * scale)
    let image = page.thumbnail(of: size, for: .mediaBox)
    guard let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else { fail("can't draw the page") }
    return cg
}

var cgImage: CGImage
if url.pathExtension.lowercased() == "pdf" {
    cgImage = pageImage(url)
} else {
    guard let image = NSImage(contentsOf: url), let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        fail("can't open the picture")
    }
    cgImage = cg
}

if args.count >= 4 && args[2] == "--render" {
    let rep = NSBitmapImageRep(cgImage: cgImage)
    guard let png = rep.representation(using: .png, properties: [:]) else { fail("can't write the PNG") }
    try! png.write(to: URL(fileURLWithPath: args[3]))
    print("rendered \(cgImage.width)x\(cgImage.height) -> \(args[3])")
    exit(0)
}

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false   // codes and numbers: don't "correct" them into words
let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
do { try handler.perform([request]) } catch { fail("Vision: \(error)") }
for observation in request.results ?? [] {
    guard let best = observation.topCandidates(1).first else { continue }
    let b = observation.boundingBox
    let line: [String: Any] = ["text": best.string, "confidence": best.confidence,
                               "x": b.origin.x, "y": b.origin.y, "w": b.size.width, "h": b.size.height]
    let data = try! JSONSerialization.data(withJSONObject: line)
    print(String(data: data, encoding: .utf8)!)
}
