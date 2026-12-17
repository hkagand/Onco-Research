"use strict";
const caseTimeline = (() => {
  const get = id=>document.getElementById(id);
  const geometry = get("geometry");
  const afterGeometry = geometry.nextElementSibling;
  const mount = get("outcomeMap");
  const compound = get("timeCompound"), side = get("timeSide");
  const slider = get("timeStep"), layer = get("timeLayer");
  const controls = get("outcomeTimeControls"), canvas = get("timeChart");
  let run = null, linkedRNA = false;

  function drawChart(frames, frame, threshold) {
    const context=canvas.getContext("2d");
    const {width,height}=canvas;
    const left=60,right=width-24,top=16,bottom=height-55;
    const x=time=>left+(right-left)*time/frames.at(-1).time;
    const y=value=>bottom-(bottom-top)*value;
    context.clearRect(0,0,width,height);
    context.font="16px system-ui";
    context.fillStyle="#384b64";
    for (const ratio of [0,.25,.5,.75,1]) {
      context.strokeStyle="#dbe3ef";
      context.beginPath();
      context.moveTo(left,y(ratio)); context.lineTo(right,y(ratio)); context.stroke();
      context.fillText(format(100*ratio)+"%",5,y(ratio)+5);
    }
    function line(values,color,dashes=[]) {
      context.beginPath();
      context.strokeStyle=color;
      context.lineWidth=2.6;
      context.setLineDash(dashes);
      values.forEach(([time,value],i)=>context[i?"lineTo":"moveTo"](x(time),y(value)));
      context.stroke();
      context.setLineDash([]);
    }
    line([[0,threshold],[frames.at(-1).time,threshold]],"#909aab",[5,5]);
    line(frames.map(f=>[f.time,f.mean]),"#126591");
    if(frame.core!==null) line(frames.map(f=>[f.time,f.core]),"#116959",[8,4]);
    if(frame.occupancy!==null) line(frames.map(f=>[f.time,f.occupancy]),"#8c4694");
    context.strokeStyle="#53617a";
    context.lineWidth=1.4;
    context.beginPath();
    context.moveTo(x(frame.time),top); context.lineTo(x(frame.time),bottom); context.stroke();
    context.fillText("0 sa",left,bottom+25);
    const end=format(frames.at(-1).time)+" sa";
    context.fillText(end,right-context.measureText(end).width,bottom+25);
    let offset=left;
    for(const [label,color,visible] of [["Tümör geneli","#126591",true],
        ["İç bölge","#116959",frame.core!==null],["Hedef doluluğu","#8c4694",frame.occupancy!==null]]) {
      if(visible){
        context.fillStyle=color;
        context.fillText(label,offset,bottom+49);
        offset+=context.measureText(label).width+25;
      }
    }
  }

  function closeMap() {
    mount.hidden=true;
    if(geometry.parentElement===mount) {
      readerMain.insertBefore(geometry,afterGeometry);
      compoundVolume=null;
      delete readerMain.dataset.reviewScene;
      update(false);
      drawSurface();
    }
    get("timeShowMap").textContent="Kesit ve 3B haritayı aç";
  }

  function showFrame(focus=false) {
    if(!run) return;
    const scenario=run.scenarios.find(row=>row.compound.key===compound.value);
    if(!scenario) return;
    const frames=scenario.timeline[Number(side.value)];
    slider.max=frames.length-1;
    const index=Number(slider.value);
    const frame=frames[index];
    const threshold=normalizedSpreadThreshold();
    const stats=summarizeTimeline(frames,threshold);
    const percent=value=>"%"+format(100*value);
    const hours=value=>format(value)+" sa";
    get("timeNow").value=hours(frame.time);
    layer.options[1].disabled=!frame.occupied;
    if(!frame.occupied) layer.value="free";
    drawChart(frames,frame,threshold);
    const locationText=frame.core===null ? "Maskede bu tanıma uyan iç bölge yok."
      : stats.arrival===null ? "İç bölge ortalaması "+percent(threshold)+" eşiğine bu sürede ulaşmadı."
      : "İç bölge ortalaması yaklaşık "+hours(stats.arrival)+" içinde eşiğe ulaştı. Simülasyonda eşik üstünde "+hours(stats.duration)+" kaldı."+
        (stats.activeAtEnd?" Son karede hâlâ eşik üstünde.":"");
    const absolute= scenario.kinetic ? " · " + format(frame.mean*scenario.kinetic.external) + " µM" : "";
    get("timeStats").textContent="Bu saatte tümör ortalaması "+percent(frame.mean)+" (dış başlangıca göre)"+absolute+". "+
      (frame.core===null?"":"İç bölge "+percent(frame.core)+". ")+locationText;
    const binding=get("timeBinding");
    binding.textContent=scenario.kinetic
      ? "Ortalama hedef doluluğu "+percent(frame.occupancy)+" · bağlı ilaç "+
        format(frame.occupancy*scenario.kinetic.target)+" µM. Serbest ilaç çekilirse modellenen hedef ayrılma yarı ömrü "+
        hours(Math.LN2/scenario.kinetic.off)+"."
      : "Hedefte kalma süresi için eşleşen bağlanma ve ayrılma ölçümü gerekiyor.";
    if(scenario.kinetic) {
      const detail=document.createElement("small");
      detail.textContent=" Kinetik girdisi · "+scenario.kinetic.source+".";
      binding.append(detail);
    }
    const protein=get("timeProtein");
    const reference=proteinStructures.find(item=>item.id===scenario.compound.structure);
    if(reference) {
      const sample=drugPanel.snapshot(), expression=sample[reference.gene];
      protein.textContent=reference.gene+" · deneysel referans "+reference.id+". "+
        (linkedRNA && Number.isFinite(expression)
          ? "Bu vakadaki RNA ifadesi "+format(expression)+" log₂(TPM+1). "
          : "");
      const link=document.createElement("a");
      link.href="#proteinWorkspace";
      link.textContent="Bağlanma cebini 3B aç";
      link.onclick=()=>document.dispatchEvent(new CustomEvent("onco-open-protein-reference",{detail:reference.id}));
      protein.append(link);
    } else protein.textContent="Bu bileşik için eşleşen deneysel protein kompleksi katalogda yok.";
    if(!mount.hidden){
      const kind=layer.value==="occupied"?"hedef doluluğu":"serbest ilaç";
      showCompoundVolume(run.item,{points:scenario.fields[0].points,
        values:frame[layer.value],areas:run.areas,
        label:scenario.compound.label+" · "+hours(frame.time)+" · "+kind},run.previewImage,focus);
    }
  }

  function render(analysis, isRNA) {
    linkedRNA=isRNA;
    const changed=run!==analysis;
    if(changed) closeMap();
    run=analysis;
    controls.hidden=!run;
    get("outcomeTimeStatus").textContent=!run?"Bir simülasyon çalıştırıldığında zaman grafiği burada açılır."
      : run.linkable ? "Vakaya bağlı maske · Araştırma simülasyonu."
      : run.source+" · Örnek simülasyon.";
    if(!run)return;
    if(changed){
      compound.replaceChildren(...run.scenarios.map(row=>new Option(row.compound.label,row.compound.key)));
      slider.max=run.scenarios[0].timeline[0].length-1;
      slider.value=slider.max;
    }
    showFrame();
  }

  for(const control of [compound,side,slider,layer]) control.addEventListener("input",()=>showFrame());
  get("timeShowMap").onclick=()=>{
    if(!mount.hidden){closeMap();return;}
    if(!run)return;
    mount.hidden=false;
    mount.append(geometry);
    get("timeShowMap").textContent="Kesit ve 3B haritayı kapat";
    showFrame(true);
  };
  return {render,closeMap};
})();
