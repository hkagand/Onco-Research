"use strict";
(() => {
  let owner=null, draft=null, method="", seedPending=false, approved=null;
  const panel=ui.candidatePanel, notice=ui.candidateStatus;
  const approveAndSpread=document.getElementById("acceptAndSpread");
  const protocol=document.getElementById("intakeProtocol");
  let previewItem=null, pendingBreast=null, shownRegions=[];
  let report={state:"idle",text:""};

  function publishReview(state,text) {
    report={state,text};
    notice.textContent=text;
    document.dispatchEvent(new Event("onco-imaging-review"));
  }

  function noCandidate() {
    publishReview("no-candidate","Bu incelemede aday bölge işaretlenmedi. Bu model çıktısı tümör olasılığını dışlamaz.");
  }

  globalThis.readImagingReview=()=>owner===image ? {...report} : {state:"idle",text:""};
  const breastFile=ui.breastPost;
  function cancelBreast() {
    if (pendingBreast) pendingBreast.abort();
    pendingBreast=null;
  }
  function reviewButtons(){
    ui.acceptCandidate.hidden=!draft;
    approveAndSpread.hidden=!draft;
    ui.discardCandidate.hidden=!draft && !seedPending;
    ui.removeCandidate.hidden=!approved||mask!==approved;
    ui.saveCandidate.hidden=!approved||mask!==approved||!approved.affine;
    panel.hidden=!image||Boolean(mask && mask!==approved);
    ui.candidateControls.hidden=Boolean(mask);
    ui.flairCandidateControls.hidden=protocol.value!=="flair";
    ui.breastCandidateControls.hidden=protocol.value!=="breast";
    ui.flairRegions.hidden=!draft||Boolean(mask)||shownRegions.length<2;
    ui.runBreastCandidate.disabled=Boolean(pendingBreast)||!breastFile.files.length;
  }
  function reset(){
    cancelBreast();draft=null;previewItem=null;seedPending=false;method="";shownRegions=[];
    ui.flairRegionChoice.replaceChildren();
    ui.flairRegionCount.textContent="";
    publishReview("idle","");
    reviewButtons();
  }
  document.addEventListener("onco-imaging-change",()=>{
    if(owner!==image) {
      ui.flairConfirm.checked=false;
      breastFile.value="";
    }
    if(owner!==image || (mask && mask!==approved) || ui.image.disabled){owner=image;reset();}
    if(approved && mask!==approved)approved=null;
    reviewButtons();
  });
  function preview(values,label){
    const item={dims:image.dims,affine:image.affine,spacingMm:image.spacingMm,values};
    const region=measure(item);if(!region.count)throw Error("Aday boş.");
    draft=values;previewItem=item;method=label;
    const centerSlice = Math.round(region.sum[2]/region.count);
    ui.slice.value = centerSlice;
    publishReview("candidate","İncelenecek bölge · " + method + ". Mor sınır " +
      (region.lo[2]+1) + "–" + (region.hi[2]+1) + ". kesitlerde. Taslak hacmi " +
      format(region.count*voxelVolume(image.affine)/1000) + " mL. Bölge hekim incelemesi bekliyor.");
    ui.surfaceDetails.open=true;
    ui.surfaceMode.value="shape";
    ui.surfaceCut.value="100";
    reviewButtons();update(false);drawSurface();
  }
  globalThis.getDraftVolume=()=>owner===image ? previewItem : null;
  globalThis.previewCandidateAt=i=>Boolean(draft && owner===image && !mask && draft[i]);
  function previewFlairRegion() {
    const index=Number(ui.flairRegionChoice.value);
    if (!shownRegions[index]) return;
    preview(flairRegionMask(shownRegions[index],image.values.length),"FLAIR adayı " + (index+1));
  }
  ui.flairRegionChoice.addEventListener("change",previewFlairRegion);
  ui.autoCandidate.onclick=()=>{
    reset();update(false);drawSurface();
    if(!ui.flairConfirm.checked) {
      publishReview("pending","FLAIR modelini uygulamak için çekim ve hazırlama bilgilerini doğrulayın.");
      return;
    }
    const spacing=image?.affine && [0,1,2].map(i=>Math.hypot(...image.affine.map(r=>r[i])));
    if(!spacing || spacing.some(h=>Math.abs(h-1)>.05)) {
      publishReview("unavailable","Görüntü değerlendirilemedi. Bu model yaklaşık 1 mm izotropik beyin FLAIR serisi gerektirir.");
      return;
    }
    try {
      const {count,regions,largestFraction}=flairProposals(image);
      if(regions[0]?.length>TRANSPORT_MAX_VOXELS) {
        publishReview("unavailable","Model pozitif sinyal alanının %" + format(100*largestFraction) +
          " kadarını tek adayda işaretledi. Aday, taşınım modelinin boyut sınırını aşıyor. Radyoloji incelemesi gerekli.");
        return;
      }
      if(!count) {noCandidate();return;}
      shownRegions=regions;
      const voxelMl=voxelVolume(image.affine)/1000;
      regions.forEach((voxels,index)=>ui.flairRegionChoice.add(
        new Option("Aday " + (index+1) + " · " + format(voxels.length*voxelMl) + " mL", index)));
      ui.flairRegionCount.textContent=count>regions.length
        ? count + " bağlı bileşenden hacmi en büyük " + regions.length + " aday gösteriliyor."
        : regions.length + " aday bölge gösteriliyor.";
      previewFlairRegion();
    } catch (error) {
      publishReview("unavailable","Görüntü değerlendirilemedi. " + error.message);
    }
  };
  function findOnPreparedFlair(){
    if (!image || mask || ui.image.disabled || protocol.value !== "flair") return;
    if(ui.flairConfirm.checked) ui.autoCandidate.click();
    else publishReview("pending","FLAIR serisinin hazırlanmış olduğunu onaylayıp aday incelemesini başlatın.");
  }
  function evaluateIntake() {
    if (!image || mask) return;
    if (protocol.value === "flair") findOnPreparedFlair();
    else if (protocol.value === "breast") {
      if (breastFile.files.length) runBreast();
      else publishReview("pending","Meme DCE incelemesi için aynı çekimin erken kontrast sonrası fazını yükleyin.");
    } else publishReview("unavailable","Otomatik inceleme için görüntü protokolünü seçin.");
  }
  protocol.addEventListener("change", () => {
    reset();update(false);drawSurface();evaluateIntake();
  });
  document.addEventListener("onco-new-image", event => {
    const name=event.detail?.name || "";
    const openingDemo=readerMain.dataset.exampleSource?.startsWith("BraTS 01019 · maskesiz");
    const brats=openingDemo || /^BraTS(?:20\d{2})?[_-].*[_-]flair\.nii(?:\.gz)?$/i.test(name);
    protocol.value=brats?"flair":"";
    queueMicrotask(()=>{
      if(brats) ui.flairConfirm.checked=true;
      reviewButtons();
      evaluateIntake();
    });
  });
  async function runBreast() {
    if (!image || mask || protocol.value !== "breast" || pendingBreast || !breastFile.files.length) return;
    const pre = imageNiftiFile, post = breastFile.files[0];
    if (!pre || location.protocol !== "http:" || location.hostname !== "127.0.0.1") {
      publishReview("unavailable","Meme DCE incelemesi için iki fazı yerel görüntüleme uygulamasında açın.");
      return;
    }
    if (!(pre.size && post.size) || pre.size>160*1024*1024 || post.size>160*1024*1024) {
      publishReview("unavailable","Her bir NIfTI fazı en fazla 160 MiB olabilir.");
      return;
    }
    reset();update(false);drawSurface();
    const runner=new AbortController();
    pendingBreast=runner;
    reviewButtons();
    const currentImage=image;
    publishReview("running","Meme DCE incelemesi sürüyor. Yüksek çözünürlüklü seriler CPU’da uzun sürebilir.");
    try {
      const response = await fetch("/api/segment/breast", {
        method:"POST",
        headers:{"X-Onco-Pre-Bytes":String(pre.size)},
        body:new Blob([pre,post],{type:"application/octet-stream"}),
        signal:runner.signal
      });
      if(runner!==pendingBreast || image!==currentImage || mask) return;
      if(response.status===204) {noCandidate();return;}
      if(!response.ok) {
        const result=await response.json();
        throw Error(result.error || "Meme DCE modeli tamamlanamadı.");
      }
      const candidate=await read(new File([await response.blob()],"duke-mask.nii.gz"));
      if (runner!==pendingBreast || image!==currentImage || mask) return;
      if (!match(image,candidate)) throw Error("Model maskesi ana görüntüyle hizalanmadı.");
      preview(candidate.values,"Meme DCE · Zhang 3B modeli");
    } catch (error) {
      if (runner===pendingBreast) publishReview("unavailable","Görüntü değerlendirilemedi. " + error.message);
    } finally {
      if(runner===pendingBreast) pendingBreast=null;
      reviewButtons();
    }
  }
  ui.runBreastCandidate.addEventListener("click",runBreast);
  breastFile.addEventListener("change",()=>{
    reset();update(false);drawSurface();
    evaluateIntake();
  });
  const demoButton = document.getElementById("flairDemo");
  demoButton.onclick = async () => {
    if (ui.image.disabled) return;
    ui.image.disabled = ui.mask.disabled = demoButton.disabled = true;
    ui.status.textContent = "Maskesiz BraTS örneği açılıyor…";
    try {
      const [encoded] = await optionalImagingExample("01019");
      const bytes = Uint8Array.from(atob(encoded), character => character.charCodeAt(0));
      const scan = await read(new File([bytes], "BraTS2021_01019_flair.nii.gz"));
      if (location.hash !== "#myfiles") return;
      image = scan;
      imageNiftiFile=null;
      mask = null;
      uploaded.image = uploaded.mask = false;
      ui.image.value = ui.mask.value = "";
      readerMain.dataset.exampleSource = "BraTS 01019 · maskesiz örnek";
      document.getElementById("intakeProtocol").value = "flair";
      clearTransport();
      update();
      document.dispatchEvent(new Event("onco-new-image"));
      ui.status.textContent = readerMain.dataset.exampleSource;
    } catch (error) {
      ui.status.textContent = "Örnek açılamadı. " + error.message;
    } finally {
      ui.image.disabled = ui.mask.disabled = demoButton.disabled = false;
      publishCaseImaging();
    }
  };
  ui.seedCandidate.onclick=()=>{
    reset();picking=false;seedPending=true;reviewButtons();update(false);
    notice.textContent="Şüpheli bölgenin içindeki bir noktaya tıklayın.";
  };
  ui.startBounds.addEventListener("click",()=>{reset();update(false);drawSurface();});
  ui.scan.addEventListener("click",e=>{
    if(!seedPending||mask||!image)return;
    const rect=ui.scan.getBoundingClientRect(),scale=Math.min(rect.width/ui.scan.width,rect.height/ui.scan.height);
    const x=Math.floor((e.clientX-rect.left-(rect.width-ui.scan.width*scale)/2)/scale);
    const y=Math.floor((e.clientY-rect.top-(rect.height-ui.scan.height*scale)/2)/scale);
    const [nx,ny]=image.dims;
    if(x<0||x>=nx||y<0||y>=ny)return;
    seedPending=false;
    try{preview(seededRegion(image,x+nx*(y+ny*Number(ui.slice.value)),Number(ui.seedRadius.value),Number(ui.seedBand.value)),"Noktadan büyütülen aday");}
    catch(err){notice.textContent=err.message;reviewButtons();}
  });
  ui.discardCandidate.onclick=()=>{reset();update(false);drawSurface();};
  ui.flairConfirm.addEventListener("change",()=>{
    if (ui.flairConfirm.checked) ui.autoCandidate.click();
    else {reset();update(false);drawSurface();evaluateIntake();}
  });
  for(const field of [ui.seedRadius,ui.seedBand])field.addEventListener("change",()=>{reset();update(false);drawSurface();});
  ui.acceptCandidate.onclick=()=>{
    if(!draft||owner!==image||mask)return;
    mask={dims:image.dims,affine:image.affine,spacingMm:image.spacingMm,values:draft,origin:method};
    approved=mask;uploaded.mask=true;draft=null;previewItem=null;clearTransport();update();publishCaseImaging();
    publishReview("reviewed",method+" hekim tarafından araştırma hesabı için seçildi.");
    reviewButtons();
  };
  approveAndSpread.onclick=()=>{
    ui.acceptCandidate.click();
    if (mask !== approved) return;
    transportForm.requestSubmit();
    const details=ui.surfaceDetails;
    details.open=true;
    const calculated=Boolean(readBindingTransportSnapshot());
    document.getElementById("surfaceMode").value=calculated ? "1" : "shape";
    document.getElementById("surfaceCut").value=calculated ? "55" : "100";
    drawSurface();
    document.getElementById("spreadJump").click();
    details.scrollIntoView({block:"start"});
    if (!readBindingTransportSnapshot()) notice.textContent += " " + transportStatus.textContent;
  };
  ui.saveCandidate.onclick=()=>{
    if(mask!==approved||!approved.affine) return;
    const blob=new Blob([encodeResearchMask(approved)],{type:"application/octet-stream"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;
    link.download="onco-incelenmis-maske.nii";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  ui.removeCandidate.onclick=()=>{
    if(mask!==approved)return;
    mask=null;approved=null;uploaded.mask=false;reset();clearTransport();update();publishCaseImaging();
    publishReview("pending","Seçilen maske kaldırıldı. Aday incelemesini yeniden başlatabilirsiniz.");
  };
  owner=image;reviewButtons();
})();
