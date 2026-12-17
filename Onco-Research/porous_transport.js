"use strict";
const TRANSPORT_MAX_VOXELS=300_000;
function transport(item, diffusion, loss, clearance, hours, permeabilities, collect=null, budget=240000000, flow=null) {
  return solveTransport(prepareTransport(item), diffusion, loss, clearance, hours, permeabilities, collect, budget, flow);
}

function prepareTransport(item) {
  if(!item) throw Error('Yayılımı hesaplamak için önce bir bölge maskesi açın.');
  const axes = item.affine?[0,1,2].map(j => item.affine.map(row=>row[j])):null;
  const spacing = axes?axes.map(axis=>Math.hypot(...axis)):item.spacingMm;
  if(!spacing?.every(h=>Number.isFinite(h)&&h>0))
    throw Error('Maskenin mm cinsinden voksel aralığı eksik. Kaynak MR/DICOM geometrisini koruyarak maskeyi yeniden dışa aktar.');
  if(axes?.some((axis,i)=>axes.slice(i+1).some((other,j)=>
    Math.abs(axis.reduce((dot,v,k)=>dot+v*other[k],0))>1e-4*spacing[i]*spacing[i+j+1])))
    throw Error('Taşınım için dik eksenli fiziksel grid gerekli.');
  const [nx,ny,nz]=item.dims;
  const ids=new Map(), points=[];
  item.values.forEach((v,i)=>{if(v===1){ids.set(i,points.length);points.push(i);}});
  const n=points.length;
  if(!n||n>TRANSPORT_MAX_VOXELS) throw Error('Taşınım için 1–300.000 tümör vokseli gerekli.');
  const stride=[1,nx,nx*ny], dims=[nx,ny,nz];
  const neighbors=new Int32Array(n*6).fill(-1), boundary=[];
  for(let i=0;i<n;i++){
    const p=points[i];
    for(let face=0;face<6;face++){
      const axis=face>>1, sign=face%2?1:-1;
      const coord=Math.floor(p/stride[axis])%dims[axis];
      const j=coord+sign>=0&&coord+sign<dims[axis]?ids.get(p+stride[axis]*sign):undefined;
      if(j===undefined)boundary.push(i*6+face);
      else neighbors[i*6+face]=j;
    }
  }
  const surface=new Set(boundary.map(face=>Math.floor(face/6)));
  const core=points.map((_,i)=>i).filter(i=>!surface.has(i)&&
    [0,1,2,3,4,5].every(face=>!surface.has(neighbors[6*i+face])));
  return {points, neighbors, boundary, core, stride, dims, spacing};
}

function bindingStep(free, bound, target, on, off, dt) {
  // Exact isolated reaction B' = on (total - B)(target - B) - off B.
  const total = free + bound;
  const sum = total + target;
  const delta = Math.hypot(on * (total - target), Math.sqrt(off * (2 * on * sum + off)));
  const equilibrium = 2 * on * total * target / (on * sum + off + delta);
  const gap = bound - equilibrium;
  const decay = Math.exp(-delta * dt);
  const updated = equilibrium + gap * decay / (1 - on * gap * (-Math.expm1(-delta * dt)) / delta);
  return Math.max(0, Math.min(total, target, updated));
}

function solveTransport(grid, diffusion, loss, clearance, hours, permeabilities, collect=null, budget=240000000, flow=null, history=null) {
  if (![diffusion,hours].every(v=>Number.isFinite(v)&&v>0) ||
      ![loss,clearance,...permeabilities].every(v=>Number.isFinite(v)&&v>=0))
    throw Error('Geçersiz taşınım parametresi.');
  const {points,neighbors,boundary,core,stride,dims,spacing}=grid;
  const n=points.length;
  const axis=flow?.axis ?? 0;
  const drop=flow?.drop ?? 0, conductivity=flow?.conductivity ?? 0, porosity=flow?.porosity ?? 1;
  if(![0,1,2].includes(axis)||!Number.isFinite(drop)||!Number.isFinite(conductivity)||conductivity<0||
     !Number.isFinite(porosity)||porosity<=0||porosity>1)throw Error('Darcy akış parametrelerini kontrol edin.');
  let minIndex=Infinity,maxIndex=-Infinity;
  for(const p of points){
    const pos=Math.floor(p/stride[axis])%dims[axis];
    minIndex=Math.min(minIndex,pos);maxIndex=Math.max(maxIndex,pos);
  }
  const length=(maxIndex-minIndex+1)*spacing[axis];
  const darcy=conductivity*drop/length, velocity=darcy/porosity;
  const advRate=Math.abs(velocity)/spacing[axis];
  const upstreamFace=axis*2+(velocity<0?1:0);
  const downstreamFace=axis*2+(velocity<0?0:1);
  const voxelMm3=spacing.reduce((a,b)=>a*b,1);
  const surfaceMm2=boundary.reduce((total,face)=>total+voxelMm3/spacing[(face%6)>>1],0);
  const diff=spacing.map(h=>diffusion/(h*h));
  const dtSteps=Math.max(96,Math.ceil(2*hours*(4*diff.reduce((a,b)=>a+b,0)+loss+advRate)));
  if(dtSteps*n*6>budget) throw Error('Grid veya süre bu hesaplama sınırını aşıyor.');
  const dt=hours/dtSteps, voxelMl=spacing.reduce((a,b)=>a*b,1)/1000;
  const kinetic=history?.kinetic;
  const on=kinetic?.on * kinetic?.external;
  const target=kinetic?.target / kinetic?.external;
  if (kinetic && ![on,target,kinetic.off].every(v=>Number.isFinite(v)&&v>0))
    throw Error('Bağlanma katsayıları pozitif ve sonlu olmalı.');
  const bound=kinetic ? new Float64Array(n) : null;
  const saveAt=new Map();
  if (history) for(let index=0;index<=history.intervals;index++)
    saveAt.set(Math.round(index*dtSteps/history.intervals),index);
  return permeabilities.map((permeability,scenario)=>{
    const robin=spacing.map(h=>1/(h*(1/permeability+h/(2*diffusion))));
    const field=new Float64Array(n), next=new Float64Array(n), auc=new Float64Array(n);
    if(bound) bound.fill(0);
    if (history) history.capture(scenario,0,0,field,bound,target,core);
    let input=0, cleared=0, residual=0, carriedIn=0, carriedOut=0;
    for(let step=0;step<dtSteps;step++){
      const external=Math.exp(-clearance*(step+.5)*dt);
      let mass=0, inward=0, lost=0;
      for(let i=0;i<n;i++){
        const c=field[i]; let change=-loss*c;
        lost+=loss*c;
        for(let face=0;face<6;face++){
          const j=neighbors[i*6+face], axis=face>>1;
          if(j>=0)change+=diff[axis]*(field[j]-c);
          else {const flux=robin[axis]*(external-c);change+=flux;inward+=flux;}
        }
        if(advRate){
          const upstream=neighbors[i*6+upstreamFace];
          const entering=upstream<0 ? external : field[upstream];
          change+=advRate*(entering-c);
          if(upstream<0){inward+=advRate*external;carriedIn+=advRate*external*dt;}
          if(neighbors[i*6+downstreamFace]<0){inward-=advRate*c;carriedOut+=advRate*c*dt;}
        }
        next[i]=c+dt*change;
        if(bound){
          const updated=bindingStep(next[i],bound[i],target,on,kinetic.off,dt);
          next[i]+=bound[i]-updated;
          bound[i]=updated;
        }
        mass+=next[i]+(bound?bound[i]:0);
        auc[i]+=(c+next[i])*dt/2;
      }
      field.set(next);
      input+=inward*dt;cleared+=lost*dt;
      residual=Math.max(residual,Math.abs(mass-input+cleared));
      if(saveAt.has(step+1))
        history.capture(scenario,saveAt.get(step+1),(step+1)*dt,field,bound,target,core);
    }
    const physics={axis,drop,conductivity,porosity,length_mm:length,darcy_mm_h:darcy,velocity_mm_h:velocity,
      peclet:Math.abs(velocity)*length/diffusion,damkohler_diffusion:loss*length*length/diffusion,
      boundary_area_mm2:surfaceMm2,volume_ml:n*voxelMl,adv_in_ml:carriedIn*voxelMl*porosity,
      adv_out_ml:carriedOut*voxelMl*porosity,steps:dtSteps,mass_error_ml:residual*voxelMl*porosity};
    if(collect)collect(points,auc,scenario,field,physics);
    const mean=values=>values.reduce((s,v)=>s+v,0)/values.length;
    return [permeability,mean(auc),core.length?mean(core.map(i=>auc[i])):null,mean(field),physics.mass_error_ml];
  });
}
