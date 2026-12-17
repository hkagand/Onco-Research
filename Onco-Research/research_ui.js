"use strict";

function revealLinkedSection() {
  let id;
  try {
    id = decodeURIComponent(location.hash.slice(1));
  } catch {
    return;
  }
  const target = document.getElementById(id);
  if (!target) return;
  for (let parent = target; parent; parent = parent.parentElement) {
    if (parent instanceof HTMLDetailsElement) parent.open = true;
  }
  target.scrollIntoView({block: "start"});
}

window.addEventListener("hashchange", revealLinkedSection);
if (location.hash) revealLinkedSection();

for (const table of document.querySelectorAll("table")) {
  if (table.parentElement.style.overflowX === "auto") continue;
  const scroll = document.createElement("div");
  scroll.className = "table-scroll";
  scroll.tabIndex = 0;
  scroll.setAttribute("aria-label", "Araştırma sonuç tablosu");
  table.replaceWith(scroll);
  scroll.append(table);
}

const readerMain = document.querySelector('main[data-view]');
const readerPages = {
  brain: ['Örnek MR serileri', 'Bir seri seçip aç. Prostat örneğinde maske tüm organı, beyin örneklerinde BraTS işaretlemesindeki pozitif etiketlerin birleşimini gösterir.'],
  example: ['Örnek görüntü', 'Bu, bilgisayarda oluşturulmuş bir örnek. Kesit çubuğunu kaydırarak yeşil alanın şeklinin nasıl değiştiğine bak.'],
  myfiles: ['Kendi MR dosyam', 'MR serisini yükle. Hazırlanmış beyin FLAIR’da sınır taslağını incele. Diğer serilerde aynı görüntüye ait bir maske yükleyebilir veya bölgeyi işaretleyebilirs.'],
  findings: ['İlaç araştırmasında ne öğrendik?', 'Bu sonuçlar farklı araştırma gruplarından geliyor. Açtığın görüntüye özel bir ilaç seçimi sunmuyor.']
};
const workspaceRoutes = {
  compoundWorkspace: "review", followupWorkspace: "review", caseOutcome: "outcome",
  rnaWorkspace: "rna", assistantWorkspace: "assistant",
  proteinWorkspace: "protein", microtubuleAffinity: "protein",
  "transport-workspace": "transport", transport: "transport"
};

function showReaderPage() {
  const route = location.hash.slice(1) || 'home';
  const page = workspaceRoutes[route] ||
    (Object.hasOwn(readerPages, route) || route === "home" ? route : "tools");
  if (readerMain.dataset.view==="review" && page!=="review" && compoundVolume?.previewImage) {
    compoundVolume=null;
    update(false);
    drawSurface();
  }
  readerMain.dataset.view = page;
  if (page === "review") delete readerMain.dataset.reviewScene;
  if (readerPages[page]) {
    document.getElementById('readerTitle').textContent = readerPages[page][0];
    document.getElementById('readerHint').textContent = readerPages[page][1];
  }
  if (page === 'example') document.getElementById('demo').click();
  if (page === 'myfiles' && !readerMain.dataset.exampleSource && !uploaded.image && !uploaded.mask) {
    uploaded.image = uploaded.mask = false;
    delete readerMain.dataset.exampleSource;
    image = null;
    mask = null;
    clearTransport();
    ui.status.textContent = 'Görüntü dosyanı seçerek başlayabilirsin.';
    for (const key of ['volume','extent','center','voxelExtent']) ui[key].textContent = '—';
    for (const canvas of [ui.scan, ui.surface]) canvas.width = canvas.width;
    ui.overlayControls.hidden = true;
    ui.overlayNote.textContent = '';
    ui.position.value = '';
    ui.slice.max = 0;
    ui.measurementNote.textContent = 'Ölçüm için işaretleme dosyası gerekli.';
    publishCaseImaging();
  }
  if ((page === "tools" && route !== "tools") || Object.hasOwn(workspaceRoutes,route)) revealLinkedSection();
  else window.scrollTo(0, 0);
}
document.addEventListener('onco-imaging-change', () => { ui.imageCheck.dataset.empty = String(!image && !mask); });
window.addEventListener('hashchange', showReaderPage);
showReaderPage();

const linkedButton = document.getElementById('runLinkedCase');
const linkedMessage = document.getElementById('linkedMessage');
const linkedResult = document.getElementById('linkedResult');
function resetLinkedCase() {
  linkedResult.hidden = true;
  const state = readCaseImaging();
  linkedButton.disabled = state.loading || state.alignment !== 'aligned' || state.volume === '—';
  ui.showSpread.disabled = linkedButton.disabled;
  ui.spreadHint.textContent = linkedButton.disabled ? 'Turuncu yayılım haritası için aynı görüntüye ait geçerli bir işaretleme dosyası gerekiyor.' : '';
  linkedMessage.textContent = linkedButton.disabled ? 'Bu hesap için aynı konuma oturan görüntü ve işaretleme dosyası gerekli.' : '';
}
document.addEventListener('onco-imaging-change', resetLinkedCase);
document.addEventListener('onco-transport-change', resetLinkedCase);
linkedButton.addEventListener('click', () => {
  resetLinkedCase();
  if (linkedButton.disabled) return;
  if (!transportForm.checkValidity()) {
    linkedMessage.textContent = 'Yayılım ayarlarını açıp geçersiz değeri düzelt.';
    return;
  }
  transportForm.requestSubmit();
  const snapshot = readBindingTransportSnapshot();
  if (!snapshot) {
    linkedMessage.textContent = transportStatus.textContent || 'Bu şekil için yayılım hesaplanamadı.';
    return;
  }
  try {
    const stats = snapshot.fields.map(field => summarizeOccupancy(field, 1, 1));
    const percent = value => value.toLocaleString('tr-TR', {style:'percent',maximumFractionDigits:1});
    const level = field => (field.reduce((sum,value) => sum + value, 0) / field.length)
      .toLocaleString('tr-TR',{maximumSignificantDigits:3});
    document.getElementById('linkedSource').textContent = mask?.origin ? mask.origin+' · kullanıcı tarafından kabul edilen taslaktan hesaplandı.' : uploaded.mask ?
      'Kaynak: yüklenen görüntü ve işaretleme. Yayılım ve bağlanma değerleri simülasyondur.' :
      'Kaynak: bilgisayarda oluşturulmuş örnek görüntü ve işaretleme.';
    document.getElementById('linkedShape').textContent = 'İşaretli hacim ' + ui.volume.textContent + '. Yayılım hesabı bu şeklin içinde yapıldı.';
    document.getElementById('linkedField').textContent = snapshot.hours + ' saat sonunda hesaplanan ortalama serbest madde düzeyi A koşulunda ' + level(snapshot.fields[0]) + ' µM, B koşulunda ' + level(snapshot.fields[1]) + ' µM.';
    document.getElementById('linkedBinding').textContent = 'Her noktadaki düzeyi bağlanma hesabına aktardık. Hedefteki ortalama doluluk A koşulunda ' + percent(stats[0].mean) + ', B koşulunda ' + percent(stats[1].mean) + '.';
    linkedResult.hidden = false;
    linkedMessage.textContent = 'A ve B aynı madde için iki farklı doku geçiş koşuludur.';
  } catch (error) {
    linkedMessage.textContent = error.message;
  }
});
resetLinkedCase();

async function optionalImagingExample(id) {
  const prostate = id === "prostate";
  const present = prostate ? typeof prostateExample !== "undefined" : typeof bratsExamples !== "undefined";
  if (!present) {
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = prostate ? "prostate_example.js" : "brats_examples.js";
      script.onload = resolve;
      script.onerror = () => {
        script.remove();
        reject(Error("Bu seri pakette yer almıyor. Araştırma dosyanızı MR ve maske ekranından yükleyebilirsiniz."));
      };
      document.head.append(script);
    });
  }
  return prostate ? prostateExample : bratsExamples[id];
}

let brainLoading = false;
const brainLoad = document.getElementById('brainLoad');
brainLoad.addEventListener('click', async () => {
  if (brainLoading) return;
  const choice = document.getElementById('brainCase');
  const status = document.getElementById('brainStatus');
  const id = choice.value;
  if (id === "synthetic") {
    location.hash = "example";
    return;
  }
  const name = id === 'prostate' ? 'QIN prostat · organ maskesi' : 'BraTS ' + id;
  brainLoading = choice.disabled = brainLoad.disabled = true;
  status.textContent = 'Dosyalar açılıyor…';
  try {
    const [scan, labels] = await Promise.all((await optionalImagingExample(id)).map((encoded, i) => {
      const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
      return read(new File([bytes], i ? 'mask.nii.gz' : 'image.nii.gz'));
    }));
    if (location.hash !== '#brain') return;
    measure(labels);
    if (!match(scan, labels)) throw Error('Görüntü ve işaretleme hizalanamadı.');
    clearTransport();
    image = scan;
    mask = labels;
    uploaded.image = uploaded.mask = true;
    ui.image.value = ui.mask.value = '';
    readerMain.dataset.exampleSource = name;
    ui.status.textContent = name;
    update();
    publishCaseImaging();
    readerMain.dataset.brainReady = 'true';
    status.textContent = name + ' açıldı. İşaretli hacim ' + ui.volume.textContent + '.';
  } catch (error) {
    status.textContent = 'Bu örnek açılamadı. ' + error.message;
  } finally {
    brainLoading = choice.disabled = brainLoad.disabled = false;
  }
});
window.addEventListener('hashchange', () => {
  delete readerMain.dataset.brainReady;
  document.getElementById('brainStatus').textContent = '';
});

ui.showBox.addEventListener("input",()=>update(false));
ui.coverThreshold.addEventListener("input",()=>{update(false);drawSurface();});
ui.coverScenario.addEventListener("input",()=>{
  const mode=document.getElementById("surfaceMode");
  if (mode.value!=="shape") mode.value=ui.coverScenario.value;
  update(false);
  drawSurface();
});
ui.startBounds.addEventListener('click',()=>{
  corners=[];picking=true;update(false);
  ui.boundsHint.textContent='İlk köşeyi görüntü üzerinde seç.';
});
ui.scan.addEventListener('click',event=>{
  if(!picking||mask||!image)return;
  const rect=ui.scan.getBoundingClientRect();
  const scale=Math.min(rect.width/ui.scan.width,rect.height/ui.scan.height);
  const left=rect.left+(rect.width-ui.scan.width*scale)/2;
  const top=rect.top+(rect.height-ui.scan.height*scale)/2;
  const xy=[Math.floor((event.clientX-left)/scale),Math.floor((event.clientY-top)/scale)];
  if(xy.some((v,j)=>v<0||v>=image.dims[j]))return;
  corners.push([...xy,Number(ui.slice.value)]);
  picking=corners.length===1;
  ui.boundsHint.textContent=picking?'Şimdi son kesite git ve karşı köşeyi seç.':'Elle seçilen kutu ölçüldü. Pembe çizgi seçtiğin kutunun sınırıdır.';
  update(false);
});
linkedButton.addEventListener('click',()=>{
  if(!linkedResult.hidden && !ui.coverageControls.hidden){
    ui.coverageControls.scrollIntoView({block:'center'});
  }
});

ui.showSpread.addEventListener("click",()=>{
  if(!compoundVolume && !readBindingTransportSnapshot()) linkedButton.click();
  const activeMask=compoundVolume?.item || mask;
  const field=activeMask && fieldForSlice(activeMask);
  if(!field) {
    ui.spreadHint.textContent=linkedMessage.textContent;
    return;
  }
  ui.spreadHint.textContent="";
  const info=inspectSpread(field,normalizedSpreadThreshold(),activeMask.dims,Number(ui.slice.value));
  if (!info.visible) ui.slice.value=info.bestSlice;
  update(false);
});
