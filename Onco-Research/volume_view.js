"use strict";

class VolumeView {
  constructor(canvas) {
    this.canvas = canvas;
    this.item = null;
    this.points = [];
    this.field = null;
    this.fieldIndex = new Map();
  }

  setVolume(item) {
    if (item === this.item) return;
    this.item = item;
    this.points = [];
    if (!item) return;
    const {dims:[nx,ny,nz],values} = item;
    const plane = nx * ny;
    const {count,lo,hi} = measure(item);
    if (!count) return;
    const spacing = item.affine
      ? [0,1,2].map(axis=>Math.hypot(...item.affine.map(row=>row[axis])))
      : item.spacingMm || [1,1,1];
    const scale = Math.max(...hi.map((high,axis)=>(high-lo[axis]+1)*spacing[axis]));
    const mid = lo.map((low,axis)=>(low+hi[axis])/2);
    const stride = Math.max(1, Math.ceil(count/100000));
    const offsets = [-1,1,-nx,nx,-plane,plane];
    let seen = 0;
    for (let i=0;i<values.length;i++) {
      if (values[i] !== 1) continue;
      const x = i%nx, y = Math.floor(i/nx)%ny, z = Math.floor(i/plane);
      const boundary = !x || x===nx-1 || !y || y===ny-1 || !z || z===nz-1 ||
        offsets.some(offset=>!values[i+offset]);
      if (!boundary && seen++%stride !== 0) continue;
      this.points.push([i,(x-mid[0])*spacing[0]/scale,(y-mid[1])*spacing[1]/scale,
        (z-mid[2])*spacing[2]/scale,z,boundary]);
    }
    this.firstSlice = lo[2];
    this.lastSlice = hi[2];
    this.voxelStep = Math.max(spacing[0],spacing[1])/scale * Math.sqrt(stride);
  }

  setField(field) {
    if (field === this.field) return;
    this.field = field;
    this.fieldIndex = new Map();
    if (field) field.points.forEach((index,offset)=>this.fieldIndex.set(index,offset));
  }

  render({yaw,pitch,zoom,cut,draft,threshold}) {
    const {canvas,points,field,fieldIndex} = this;
    const ctx = canvas.getContext("2d");
    const {width,height} = canvas;
    ctx.fillStyle = "#0d1924";
    ctx.fillRect(0,0,width,height);
    if (!points.length) return;
    const depthLimit = Math.round(this.firstSlice + cut*(this.lastSlice-this.firstSlice));
    const azimuth = yaw*Math.PI/180, elevation = pitch*Math.PI/180;
    const a = Math.cos(azimuth), b = Math.sin(azimuth);
    const c = Math.cos(elevation), d = Math.sin(elevation);
    const size = Math.min(width,height)*.86*zoom;
    const projected = [];
    for (const point of points) {
      const [index,x,y,z,slice,boundary] = point;
      if (slice>depthLimit || (!boundary && slice!==depthLimit)) continue;
      const rotated = x*b + y*a;
      projected.push([x*a-y*b,z*c-rotated*d,rotated*c+z*d,index]);
    }
    projected.sort((left,right)=>left[2]-right[2]);
    const dot = Math.max(2,Math.min(18,size*this.voxelStep*.95));
    for (const [x,y,depth,index] of projected) {
      if (field) {
        const value = field.values[fieldIndex.get(index)] || 0;
        ctx.fillStyle = value>=threshold ? SPREAD_HIT_COLOR : SPREAD_BELOW_COLOR;
      } else {
        const light = Math.round(48+Math.max(-.8,Math.min(.8,depth))*22);
        ctx.fillStyle = draft ? `hsl(292 58% ${light}%)` : `hsl(156 58% ${light}%)`;
      }
      ctx.fillRect(width/2+x*size-dot/2,height/2-y*size-dot/2,dot,dot);
    }
  }
}
