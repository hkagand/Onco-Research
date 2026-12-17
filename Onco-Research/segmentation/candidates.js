"use strict";
function adjacent(i,dims,visit){
  const [nx,ny,nz]=dims, plane=nx*ny;
  const x=i%nx,y=Math.floor(i/nx)%ny,z=Math.floor(i/plane);
  if(x)visit(i-1);if(x+1<nx)visit(i+1);
  if(y)visit(i-nx);if(y+1<ny)visit(i+nx);
  if(z)visit(i-plane);if(z+1<nz)visit(i+plane);
}
function flairProposals(image, maxShown=6){
  const {values:v,dims}=image, [nx,ny,nz]=dims, plane=nx*ny;
  let n=0,sum=0,ss=0;
  for(const value of v) {
    if(!Number.isFinite(value)) throw Error("MR serisinde geçersiz piksel değerleri var.");
    if(value>0){n++;sum+=value;ss+=value*value;}
  }
  const mean=sum/n,sd=Math.sqrt(ss/n-mean*mean);
  if(!n||!Number.isFinite(sd)||sd<=0)throw Error("Görüntüde yeterli sinyal değişimi yok.");
  const state=new Uint8Array(v.length), features=[0,0,0];
  for(let i=0;i<v.length;i++){
    if(!(v[i]>0))continue;
    const x=i%nx,y=Math.floor(i/nx)%ny,z=Math.floor(i/plane);
    features[0]=(v[i]-mean)/sd;
    for(let k=1;k<=2;k++){
      const d=k===1?2:5;
      const total=v[i-Math.min(d,x)]+v[i+Math.min(d,nx-1-x)]+
        v[i-Math.min(d,y)*nx]+v[i+Math.min(d,ny-1-y)*nx]+
        v[i-Math.min(d,z)*plane]+v[i+Math.min(d,nz-1-z)*plane];
      features[k]=(total/6-mean)/sd;
    }
    let t=0;
    while(flairTree.left[t]>=0)t=features[flairTree.feature[t]]<=flairTree.cut[t]?flairTree.left[t]:flairTree.right[t];
    state[i]=flairTree.vote[t];
  }
  const queue=new Int32Array(n);
  let count=0;
  const regions=[];
  for(let voxel=0;voxel<state.length;voxel++){
    if(state[voxel]!==1) continue;
    let next=0, size=1;
    queue[0]=voxel;
    state[voxel]=0;
    while(next<size) {
      adjacent(queue[next++],dims,j=>{
        if(state[j]!==1) return;
        state[j]=0;
        queue[size++]=j;
      });
    }
    count++;
    if(regions.length===maxShown && size<=regions[maxShown-1].length) continue;
    regions.push(queue.slice(0,size));
    regions.sort((a,b)=>b.length-a.length);
    if(regions.length>maxShown) regions.pop();
  }
  const largestFraction=regions.length ? regions[0].length/n : 0;
  return {count,regions,largestFraction};
}

function flairRegionMask(voxels, length) {
  const draft=new Uint8Array(length);
  for(const index of voxels) draft[index]=1;
  return draft;
}

function automaticFlair(image){
  const [region]=flairProposals(image,1).regions;
  if(!region) throw Error("Model bir aday bölge bulamadı.");
  return flairRegionMask(region,image.values.length);
}
function seededRegion(image,seed,radius,tolerance){
  const {values:v,dims,affine}=image,[nx,ny]=dims,plane=nx*ny;
  if(!affine || !Number.isFinite(v[seed]) || !(radius>0 && tolerance>0))throw Error("Geçerli fiziksel konum ve bir başlangıç noktası gerekli.");
  const out=new Uint8Array(v.length),q=[seed],base=v[seed],band=Math.max(Math.abs(base)*tolerance,1e-8);
  out[seed]=1;
  const sx=seed%nx,sy=Math.floor(seed/nx)%ny,sz=Math.floor(seed/plane);
  for(let h=0;h<q.length;h++)adjacent(q[h],dims,j=>{
    if(out[j]||!Number.isFinite(v[j])||Math.abs(v[j]-base)>band)return;
    const dx=j%nx-sx,dy=Math.floor(j/nx)%ny-sy,dz=Math.floor(j/plane)-sz;
    if(affine.reduce((a,r)=>a+(r[0]*dx+r[1]*dy+r[2]*dz)**2,0)>radius*radius)return;
    out[j]=1;q.push(j);
    if(q.length>500000)throw Error("Bölge çok geniş. Daha küçük arama yarıçapı seçin.");
  });
  return out;
}
