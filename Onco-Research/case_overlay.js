// Physical areas of exposed voxel faces in the orthogonal transport grid.
function computeBoundaryAreas(item, points) {
  const [nx,ny,nz]=item.dims, plane=nx*ny;
  const h=item.affine?[0,1,2].map(j=>Math.hypot(...item.affine.map(r=>r[j]))):item.spacingMm;
  return Float64Array.from(points,p=>{
    const x=p%nx,y=Math.floor(p/nx)%ny,z=Math.floor(p/plane);
    const inside=q=>item.values[q]===1;
    return ((x===0||!inside(p-1))+(x===nx-1||!inside(p+1)))*h[1]*h[2]
      +((y===0||!inside(p-nx))+(y===ny-1||!inside(p+nx)))*h[0]*h[2]
      +((z===0||!inside(p-plane))+(z===nz-1||!inside(p+plane)))*h[0]*h[1];
  });
}
function drawCaseOverlay(item,visibleMask,z,ctx){
  if(boundsOwner!==visibleMask){boundsOwner=visibleMask;maskBounds=visibleMask?measure(visibleMask):null;}
  if(manualOwner!==image){manualOwner=image;corners=[];picking=false;ui.boundsHint.textContent='';}
  ui.manualBounds.hidden=!!mask||!image;
  const box=visibleMask && maskBounds?.count ? maskBounds :
    !mask && corners.length===2 ? {lo:corners[0].map((v,j)=>Math.min(v,corners[1][j])),hi:corners[0].map((v,j)=>Math.max(v,corners[1][j]))} : null;
  ui.boxReport.textContent='';
  if(box){
    const sizes=box.lo.map((v,j)=>box.hi[j]-v+1);
    const unit=voxelVolume(item.affine)||item.spacingMm?.reduce((a,b)=>a*b,1);
    const volume=sizes.reduce((a,b)=>a*b,1)*unit/1000;
    ui.boxReport.textContent='Çevreleyen kutu: '+(Number.isFinite(volume)&&volume>0?format(volume)+' mL':sizes.join(' × ')+' görüntü noktası')+'. Kutu, bölgenin çevresindeki dokuyu ve boşlukları da kapsar.';
  }
  const field = visibleMask && fieldForSlice(visibleMask);
  ui.coverageControls.hidden = !field;
  ui.coverScenario.parentElement.hidden = Boolean(compoundVolume);
  if (field) {
    const threshold = normalizedSpreadThreshold();
    const stats = inspectSpread(field,threshold,item.dims,z);
    const width = item.dims[0], plane = width*item.dims[1];
    let surface = 0, surfaceHit = 0;
    ctx.fillStyle = SPREAD_HIT_COLOR;
    field.points.forEach((p,index)=>{
      const hit = field.values[index]>=threshold;
      const area = field.areas?.[index] || 0;
      surface += area;
      if (hit) surfaceHit += area;
      if (Math.floor(p/plane)===z) {
        ctx.fillStyle=hit?SPREAD_HIT_COLOR:SPREAD_BELOW_COLOR;
        ctx.fillRect(p%width,Math.floor((p%plane)/width),1,1);
      }
    });
    const jump=document.getElementById("spreadJump");
    jump.textContent=stats.total?"Turuncu alanın en geniş kesitine git":"İşaretli bölgenin en geniş kesitine git";
    jump.onclick=()=>{ui.slice.value=stats.bestSlice;update(false);};
    ui.coverReport.textContent = field.label + " · Eşik %" + format(threshold*100) +
      " · Hacimde %" + format(100*stats.total/field.values.length) + ". " + (
        !stats.total ? "Bu eşikte turuncu alan yok. Tepe %" + format(stats.peak*100) + "." :
        stats.visible ? "Bu kesitte %" + format(100*stats.visible/stats.onSlice) + "." :
        "Bu kesitte turuncu alan yok. En geniş alana gitmek için düğmeyi kullan."
      ) + (surface ? " Sınır yüzeyinde %" + format(100*surfaceHit/surface) + "." : "");
  }
  if(box&&ui.showBox.checked&&z>=box.lo[2]&&z<=box.hi[2]){
    ctx.strokeStyle='#ff71bd';ctx.lineWidth=1;
    ctx.strokeRect(box.lo[0]+.5,box.lo[1]+.5,box.hi[0]-box.lo[0],box.hi[1]-box.lo[1]);
  }
}
