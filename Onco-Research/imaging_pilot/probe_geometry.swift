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
context.evaluateScript("""
function decodeNifti(input, size) {
  const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
  const bytes=new Uint8Array(size);
  for(let i=0,j=0;i<input.length;i+=4){
    const a=alphabet.indexOf(input[i]), b=alphabet.indexOf(input[i+1]);
    const c=Math.max(0,alphabet.indexOf(input[i+2])), d=Math.max(0,alphabet.indexOf(input[i+3]));
    bytes[j++]=(a<<2)|(b>>4);
    if(j<size)bytes[j++]=(b<<4)|(c>>2);
    if(j<size)bytes[j++]=(c<<6)|d;
  }
  return parse(bytes.buffer);
}
""")
for (index, name) in ["scan", "segmentation"].enumerated() {
    let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[index + 1]))
    context.setObject(data.base64EncodedString(), forKeyedSubscript: "encoded" as NSString)
    context.evaluateScript("const \(name) = decodeNifti(encoded, \(data.count)); encoded = null;")
}
let result = context.evaluateScript("""
const measured = measure(segmentation);
const sizes = measured.hi.map((hi,i)=>(hi-measured.lo[i]+1)*Math.hypot(...measured.affine.map(row=>row[i])));
const slices = [segmentation.dims[2] - 1, measured.lo[2], Math.round(measured.sum[2]/measured.count), measured.hi[2]];
const plane = segmentation.dims[0] * segmentation.dims[1];
const sliceCounts = slices.map(z => segmentation.values.subarray(z*plane,(z+1)*plane).reduce((a,b)=>a+b,0));
JSON.stringify({slice_indices:slices, slice_counts:sliceCounts, aligned:match(scan,segmentation), image_affine:scan.affine, mask_affine:segmentation.affine,
  image_shape:scan.dims, mask_shape:segmentation.dims, voxels:measured.count,
  volume_ml:measured.count*voxelVolume(measured.affine)/1000, extent_mm:sizes});
""")
print(result!.toString()!)
