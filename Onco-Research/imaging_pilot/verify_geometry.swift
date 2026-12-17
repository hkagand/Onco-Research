import Foundation
import JavaScriptCore

let context = JSContext()!
context.exceptionHandler = { _, error in
    FileHandle.standardError.write(Data("\(error?.toString() ?? "JavaScript error")\n".utf8))
    exit(1)
}
let source = try String(contentsOfFile: "Onco_Research_Pilot.html", encoding: .utf8)
let start = source.range(of: "function parse(buffer)")!.lowerBound
let end = source.range(of: "function drawSurface()")!.lowerBound
context.evaluateScript(String(source[start..<end]))
let folder = URL(fileURLWithPath: CommandLine.arguments[1])
for name in ["image", "mask", "shifted_mask", "singular_mask", "empty_mask", "invalid_mask"] {
    let data = try Data(contentsOf: folder.appendingPathComponent(name + ".nii"))
    let bytes = data.map(String.init).joined(separator: ",")
    context.evaluateScript("const \(name) = parse(new Uint8Array([\(bytes)]).buffer);")
}
context.evaluateScript("""
function check(test, message) { if (!test) throw Error(message); }
const measured = measure(mask);
check(match(image, mask), 'Expected alignment');
check(!match(image, shifted_mask), 'Translated mask');
check(!match(singular_mask, singular_mask), 'Singular transforms cannot align');
check(measured.count === 48, 'Voxel count');
check(measured.count * voxelVolume(mask.affine) / 1000 === 1.152, 'Volume');
check(JSON.stringify(measured.hi.map((v,i)=>(v-measured.lo[i]+1)*[2,3,4][i])) === '[8,9,16]', 'Extents');
check(measure(empty_mask).count === 0, 'Empty mask');
let rejected = false;
try { measure(invalid_mask); } catch (error) { rejected = true; }
check(rejected, 'Nonbinary mask should be rejected');
""")
print("Verified mask geometry, affine mismatch, singular transform, empty and nonbinary masks.")
