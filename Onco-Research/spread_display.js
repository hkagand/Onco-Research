"use strict";

const SPREAD_HIT_COLOR = "#ff8b35";
const SPREAD_BELOW_COLOR = "#214a83";

function normalizedSpreadThreshold() {
  return Number(document.getElementById("coverThreshold").value)/100;
}

function inspectSpread(field, threshold, dims, slice) {
  const plane = dims[0]*dims[1];
  const bySlice = new Uint32Array(dims[2]);
  const extent = new Uint32Array(dims[2]);
  let total = 0, onSlice = 0, peak = 0, bestSlice = 0, maskSlice=0;
  field.values.forEach((value,index)=>{
    const z = Math.floor(field.points[index]/plane);
    if (z===slice) onSlice++;
    if (++extent[z]>extent[maskSlice]) maskSlice=z;
    peak = Math.max(peak,value);
    if (value<threshold) return;
    total++;
    bySlice[z]++;
    if (bySlice[z]>bySlice[bestSlice]) bestSlice = z;
  });
  return {total,onSlice,visible:bySlice[slice] || 0,peak,bestSlice:total?bestSlice:maskSlice};
}
