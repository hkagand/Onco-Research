"use strict";

// NIfTI-1 binary mask in the same physical grid as the source MRI.
function encodeResearchMask(item) {
  const original = item.values;
  const bytes = new Uint8Array(352 + original.length);
  const header = new DataView(bytes.buffer,0,352);
  header.setInt32(0,348,true);
  header.setInt16(40,3,true);
  for(let axis=0;axis<3;axis++){
    header.setInt16(42+axis*2,item.dims[axis],true);
    const spacing=Math.hypot(...item.affine.map(row=>row[axis]));
    header.setFloat32(80+4*axis,spacing,true);
  }
  for(let axis=3;axis<7;axis++) header.setInt16(42+axis*2,1,true);
  header.setInt16(70,2,true);
  header.setInt16(72,8,true);
  header.setFloat32(76,1,true);
  header.setFloat32(108,352,true);
  header.setFloat32(112,1,true);
  header.setUint8(123,2);
  header.setInt16(254,1,true);
  item.affine.forEach((row,i)=>row.forEach((value,j)=>header.setFloat32(280+16*i+4*j,value,true)));
  bytes.set([110,43,49,0],344);
  bytes.set(original,352);
  return bytes;
}
