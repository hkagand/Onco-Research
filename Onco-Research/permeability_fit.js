"use strict";

function calibratePermeability(item,args,observed,error,flow=null,validation=null) {
  if (!Number.isFinite(observed) || observed<0 || !Number.isFinite(error) || error<0)
    throw Error("Normalize ölçüm ve sıfır veya pozitif ölçüm belirsizliği girin.");
  if (validation && (!Number.isFinite(validation.hours) || validation.hours<=0 || validation.hours>24 ||
      validation.hours===args[3] || !Number.isFinite(validation.mean) || validation.mean<0))
    throw Error("Kontrol için farklı bir saat ve normalize ölçüm girin.");
  const grid=prepareTransport(item);
  const lower=.001, upper=5;
  const cache=new Map();
  const forward=(p,hours)=>solveTransport(grid,...args.slice(0,3),hours,[p],null,60000000,flow)[0][3];
  const predicted=p=>{
    if (!cache.has(p)) cache.set(p,forward(p,args[3]));
    return cache.get(p);
  };
  const left=predicted(lower),right=predicted(upper);
  if (right<=left || observed<left || observed>right)
    throw Error("Ölçüm bu süre, parametreler ve geçirgenlik aralığıyla eşleşmiyor.");
  let previous=left;
  for(let i=1;i<=8;i++){
    const current=i===8?right:predicted(lower*(upper/lower)**(i/8));
    if(current<=previous) throw Error("Bu ayarlarda tek bir geçirgenlik değeri ayırt edilemiyor.");
    previous=current;
  }
  function inverse(target){
    if(target<=left)return lower;
    if(target>=right)return upper;
    let a=lower,b=upper;
    for(let step=0;step<18;step++){
      const middle=Math.sqrt(a*b);
      if(predicted(middle)<target)a=middle;
      else b=middle;
    }
    return Math.sqrt(a*b);
  }
  const value=inverse(observed);
  const result={value,min:inverse(observed-error),max:inverse(observed+error),
    clipped:observed-error<left || observed+error>right};
  if(validation) result.check={hours:validation.hours,
    absoluteError:Math.abs(forward(value,validation.hours)-validation.mean)};
  return result;
}

function checkAnalyticPermeability() {
  const item={dims:[1,1,1],spacingMm:[1,1,1],values:new Uint8Array([1])};
  const diffusion=.12, loss=.05, expectedP=.12;
  const transfer=6/(1/expectedP+1/(2*diffusion));
  const exact=hours=>transfer/(transfer+loss)*(-Math.expm1(-(transfer+loss)*hours));
  const known=exact(1);
  return calibratePermeability(item,[diffusion,loss,0,1],known,known*.05,null,
    {hours:3,mean:exact(3)});
}
