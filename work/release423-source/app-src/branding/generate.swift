import AppKit
import CoreText

// Convert the local lettering into paths; the APK requires no font dependency.
let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let font = CTFontCreateWithName("BrushScriptMT" as CFString, 100, nil)
let characters = Array("Leica".utf16)
var glyphs = [CGGlyph](repeating: 0, count: characters.count)
precondition(CTFontGetGlyphsForCharacters(font, characters, &glyphs, characters.count))
var advances = [CGSize](repeating: .zero, count: glyphs.count)
CTFontGetAdvancesForGlyphs(font, .horizontal, glyphs, &advances, glyphs.count)
let lettering = CGMutablePath()
var x: CGFloat = 0
for (index, glyph) in glyphs.enumerated() {
    precondition(glyph != 0)
    var shift = CGAffineTransform(translationX: x, y: 0)
    lettering.addPath(CTFontCreatePathForGlyph(font, glyph, &shift)!)
    x += advances[index].width - 1.8
}
let bounds = lettering.boundingBoxOfPath
let scale = 67 / bounds.width
var transform = CGAffineTransform(a: scale, b: 0, c: 0, d: -scale,
    tx: 54 - scale * bounds.midX, ty: 54 + scale * bounds.midY)
let mark = lettering.copy(using: &transform)!
var commands = [String]()
func number(_ value: CGFloat) -> String { String(format: "%.3f", Double(value)) }
func point(_ p: CGPoint) -> String { "\(number(p.x)),\(number(p.y))" }
mark.applyWithBlock { pointer in
    let e = pointer.pointee
    switch e.type {
    case .moveToPoint: commands.append("M" + point(e.points[0]))
    case .addLineToPoint: commands.append("L" + point(e.points[0]))
    case .addQuadCurveToPoint: commands.append("Q" + point(e.points[0]) + " " + point(e.points[1]))
    case .addCurveToPoint: commands.append("C" + point(e.points[0]) + " " + point(e.points[1]) + " " + point(e.points[2]))
    case .closeSubpath: commands.append("Z")
    @unknown default: fatalError("Unsupported glyph path")
    }
}
let path = commands.joined(separator: " ")
let vectorHeader = "<vector xmlns:android=\"http://schemas.android.com/apk/res/android\" android:width=\"108dp\" android:height=\"108dp\" android:viewportWidth=\"108\" android:viewportHeight=\"108\">"
let white = "<path android:fillColor=\"#FFFFFF\" android:pathData=\"\(path)\"/>"
let red = "<path android:fillColor=\"#E60012\" android:pathData=\"M0,0 H108 V108 H0 Z\"/>"
let files = [
    "res/drawable/leica_mark.xml": vectorHeader + white + "</vector>",
    "res/drawable/leica_legacy.xml": vectorHeader + red + white + "</vector>",
    "res/mipmap-anydpi-v26/ic_launcher.xml": "<adaptive-icon xmlns:android=\"http://schemas.android.com/apk/res/android\"><background android:drawable=\"@color/leica_red\"/><foreground android:drawable=\"@drawable/leica_mark\"/><monochrome android:drawable=\"@drawable/leica_mark\"/></adaptive-icon>",
    "res/mipmap-anydpi/ic_launcher.xml": vectorHeader + red + white + "</vector>",
    "res/values/branding.xml": "<resources><color name=\"leica_red\">#E60012</color></resources>",
    "leica-camera-icon.svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"512\" height=\"512\" viewBox=\"0 0 108 108\"><rect width=\"108\" height=\"108\" rx=\"24\" fill=\"#E60012\"/><path fill=\"white\" d=\"\(path)\"/></svg>"
]
for (name, content) in files {
    let destination = root.appendingPathComponent(name)
    try FileManager.default.createDirectory(at: destination.deletingLastPathComponent(), withIntermediateDirectories: true)
    try (content + "\n").write(to: destination, atomically: true, encoding: .utf8)
}
let size = 512
let context = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8,
    bytesPerRow: size * 4, space: CGColorSpaceCreateDeviceRGB(),
    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
context.translateBy(x: 0, y: 512)
context.scaleBy(x: 512/108, y: -512/108)
context.setFillColor(CGColor(red: 230/255, green: 0, blue: 18/255, alpha: 1))
context.addPath(CGPath(roundedRect: CGRect(x: 0, y: 0, width: 108, height: 108), cornerWidth: 24, cornerHeight: 24, transform: nil))
context.fillPath()
context.setFillColor(CGColor(gray: 1, alpha: 1)); context.addPath(mark); context.fillPath()
let png = NSBitmapImageRep(cgImage: context.makeImage()!).representation(using: .png, properties: [:])!
try png.write(to: root.appendingPathComponent("leica-camera-icon.png"))
print("Generated Leica camera adaptive, legacy, monochrome and preview assets")
