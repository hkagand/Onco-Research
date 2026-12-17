// Execute after porous_transport.js in a JavaScript runtime.
function verifyTransport(){
  const check=(ok,message)=>{if(!ok)throw Error(message);};
  const mask={dims:[7,1,1],spacingMm:[1,2,3],values:new Uint8Array(7).fill(1)};
  function run(drop,permeability=0,item=mask){
    let result;
    transport(item,.12,.05,.2,1,[permeability],(points,auc,s,field,physics)=>{
      result={field:Array.from(field),physics};
    },undefined,{axis:0,drop,conductivity:.02,porosity:.25});
    return result;
  }
  const forward=run(70), back=run(-70), zero=run(0);
  check(zero.field.every(v=>v===0),'sealed, zero-flow mass');
  check(forward.field[0]>forward.field[6],'inflow upstream');
  check(Math.abs(forward.physics.velocity_mm_h-.8)<1e-12,'Darcy units');
  check(forward.field.every((v,i)=>Math.abs(v-back.field[6-i])<1e-12),'flow reversal');
  check(forward.physics.mass_error_ml<1e-12,'mass balance');
  check(forward.physics.boundary_area_mm2===82,'voxel surface area');
  const irregular={...mask,dims:[3,3,1],values:Uint8Array.from([1,1,0,1,0,0,1,1,1])};
  const shape=run(30,.1,irregular);
  check(shape.field.every(v=>v>=0 && v<=1) && shape.physics.mass_error_ml<1e-12,'concave mask');
  const one={dims:[1,1,1],spacingMm:[1,1,1],values:[1]};
  let c;
  transport(one,.12,.05,0,1,[.03],(p,a,s,f)=>{c=f[0]});
  const r=6/(1/.03+1/(2*.12)), exact=r/(r+.05)*(1-Math.exp(-(r+.05)));
  check(Math.abs(c-exact)<.0005,'analytical one-cell balance');
  return {velocity:forward.physics.velocity_mm_h,peclet:forward.physics.peclet,
    massResidual:forward.physics.mass_error_ml,analyticalAbsoluteError:Math.abs(c-exact)};
}
