"use strict";
const compoundWorkspace = (() => {
  const byId = id => document.getElementById(id);
  const form = byId("compoundForm");
  const fields = Array.from(form.querySelectorAll(".compoundChoice"));
  const status = byId("compoundStatus");
  const output = byId("compoundResults");
  const submit = form.querySelector(".compoundActions button");
  const studyChoice = byId("compoundStudy");
  const studyInfo = byId("compoundStudyInfo");
  const clinicalStatus = byId("compoundClinicalStatus");
  let revision = 0, computed = [], lastRun = null;

  function add(parent, tag, content) {
    const element = document.createElement(tag);
    element.textContent = content;
    parent.append(element);
    return element;
  }

  fields.forEach((field, index) => {
    if (index) field.add(new Option("Seçmeyin", ""));
    for (const record of compoundRecords) field.add(new Option(record.label, record.key));
    field.value = ["paklitaksel", "karboplatin", "doksorubisin"][index];
  });

  for (const [key,study] of Object.entries(compoundResponseStudies))
    studyChoice.add(new Option(study.population,key));

  function currentStudy() {
    return compoundResponseStudies[studyChoice.value];
  }

  function updateStudyInfo() {
    const study=currentStudy();
    studyInfo.textContent = study
      ? study.name + " · " + study.design
      : "Varsa karşılaştırmak istediğin çalışma grubunu seç.";
  }

  function updateMaskInfo() {
    const line=byId("compoundMaskState");
    const imaging=readCaseImaging();
    const usable=mask && uploaded.mask && (!image || imaging.alignment==="aligned") && imaging.volume!=="—";
    const source=readerMain.dataset.exampleSource || "Açık maske";
    line.replaceChildren(usable ? source + " · " + imaging.volume + " ölçülen bölge. " :
      "Taşınım için uyumlu MR ve maske gerekli. ");
    add(line,"a",usable?"MR’ı incele":"MR veya maske ekle").href="#myfiles";
  }

  function showClinicalOutcomes(card,row,study) {
    const wrapper=add(card,"div","");
    wrapper.className="outcomes";
    const arm=study?.arms[row.key];
    const percent=count=>(100*count/arm.n).toLocaleString("tr-TR",{maximumFractionDigits:1});
    function addOutcome(label,count) {
      const line=add(wrapper,"div","");
      line.className="outcome";
      add(line,"span",label);
      const value=add(line,"strong",arm?"%"+percent(count):"—");
      if (arm) value.dataset.reported="";
    }
    addOutcome("Objektif yanıt",arm?.response);
    addOutcome("Stabil hastalık",arm?.stable);
    const context=add(wrapper,"p",arm
      ? "Çalışmada gözlenen · n="+arm.n
      : study?"Seçili çalışmada bu ilaç için yanıt verisi yok.":"Çalışma seçilmedi.");
    context.className="outcomeContext";
    if (!arm) return;
    const details=add(wrapper,"details","");
    add(details,"summary","Sonuçlar ve çalışma kaynağı");
    add(details,"p",study.description);
    add(details,"p","Yanıt "+arm.response+"/"+arm.n+
      " · %95 güven aralığı %"+arm.response_ci.map(format).join("–")+" · Stabil "+arm.stable+"/"+arm.n+".");
    const [events,assessed]=arm.severe_neutropenia;
    add(details,"p","Derece 3–4 nötropeni "+events+"/"+assessed+" · %"+format(100*events/assessed)+".");
    add(details,"p",study.comparison);
    const link=add(details,"a",study.name+" · Tablo 3 ve 4");
    link.href=study.url;
    link.target="_blank";
    link.rel="noopener";
  }

  studyChoice.addEventListener("change",updateStudyInfo);
  byId("compoundStudyDemo").addEventListener("click",()=>{
    studyChoice.value="jones-2005";
    [fields[0].value,fields[1].value,fields[2].value]=["paklitaksel","dosetaksel",""];
    for (const field of fields) field.dispatchEvent(new Event("change",{bubbles:true}));
    updateStudyInfo();
  });
  updateStudyInfo();
  updateMaskInfo();

  const measuredToggle = byId("useMeasuredCompound");
  const measuredFields = byId("compoundMeasuredFields");
  const measurements = fields.map((field,index)=>{
    const card = add(measuredFields,"fieldset","");
    const legend = add(card,"legend","");
    const controls = {};
    for (const [key,label] of [["diffusion","Difüzyon (mm²/sa)"],["low","P alt sınırı (mm/sa)"],
                               ["high","P üst sınırı (mm/sa)"],["source","Ölçüm kaynağı"]]) {
      const input = add(add(card,"label",label),"input","");
      input.type = key==="source" ? "text" : "number";
      if (key==="source") input.maxLength = 160;
      else { input.min = "0"; input.step = "any"; }
      controls[key] = input;
    }
    function resetRow() {
      legend.textContent = field.selectedOptions[0].textContent;
      card.hidden = !field.value;
      for (const input of Object.values(controls)) input.value = "";
    }
    resetRow();
    field.addEventListener("change",resetRow);
    return controls;
  });
  measuredToggle.addEventListener("change",()=>{measuredFields.hidden=!measuredToggle.checked;});

  const kineticInputs = fields.map(field=>{
    const group = add(byId("compoundKineticFields"),"fieldset","");
    const legend = add(group,"legend","");
    const use = add(add(group,"label","Kinetik verisi kullan "),"input","");
    use.type = "checkbox";
    const inputs = add(group,"div","");
    inputs.hidden = true;
    const values = {};
    for (const [key,label] of [
      ["external","Dış ortamda başlangıç serbest ilaç (µM)"], ["target","Erişilebilir hedef miktarı (µM)"],
      ["on","Bağlanma katsayısı (µM⁻¹ sa⁻¹)"], ["off","Ayrılma katsayısı (sa⁻¹)"],
      ["source","Bileşik–hedef ölçüm kaynağı ve deney koşulu"]
    ]) {
      const input = add(add(inputs,"label",label),"input","");
      input.type = key==="source" ? "text" : "number";
      if (key==="source") input.maxLength = 240;
      else {input.min = "0";input.step = "any";}
      values[key] = input;
    }
    function reset() {
      const record=compoundRecords.find(row=>row.key===field.value);
      const reference=proteinStructures.find(row=>row.id===record?.structure);
      group.hidden = !reference || Boolean(reference.covalentResidue);
      legend.textContent = reference ? reference.name + " · referans " + reference.id : "";
      use.checked=false;
      inputs.hidden=true;
      for(const input of Object.values(values)) input.value="";
    }
    use.addEventListener("change",()=>{inputs.hidden=!use.checked;});
    field.addEventListener("change",reset);
    reset();
    return {use,values};
  });

  function kineticsFor(keys, synthetic) {
    const kinetics=new Map();
    for(const [index,field] of fields.entries()) {
      const {use,values}=kineticInputs[index];
      if(!use.checked || !keys.includes(field.value)) continue;
      const params=Object.fromEntries(["external","target","on","off"].map(key=>[key,values[key].valueAsNumber]));
      const source=values.source.value.trim();
      if(!source || !Object.values(params).every(value=>Number.isFinite(value)&&value>=1e-9&&value<=1e6))
        throw Error("Kinetik için dört geçerli pozitif katsayı ve ölçüm kaynağı girin.");
      kinetics.set(field.value,{...params,source});
    }
    if(synthetic && keys.includes("paklitaksel") && !kinetics.has("paklitaksel"))
      kinetics.set("paklitaksel",{external:1,target:.14,on:2,off:.6,source:"Sentetik bağlanma parametreleri"});
    return kinetics;
  }

  function measuredParameters() {
    if (!measuredToggle.checked) return null;
    const measured = new Map();
    for (const [index,field] of fields.entries()) {
      if (!field.value) continue;
      const row = measurements[index];
      const diffusion = row.diffusion.valueAsNumber, low = row.low.valueAsNumber, high = row.high.valueAsNumber;
      const source = row.source.value.trim();
      if (![diffusion,low,high].every(Number.isFinite) || diffusion<=0 || low<0 || high<low || !source) {
        throw Error(field.selectedOptions[0].textContent + " için difüzyon, P alt–üst sınırı ve kaynak gerekli.");
      }
      measured.set(field.value,{diffusion,low,high,source});
    }
    return measured;
  }

  function showCoverage() {
    if (!lastRun) return;
    const {scenarios,labels,hours,linkable} = lastRun;
    const threshold = normalizedSpreadThreshold();
    computed = [];
    scenarios.forEach((scenario,index)=>{
      const coverage = scenario.fields.map(field=>{
        let hits=0;
        field.values.forEach(value=>{if(value>=threshold) hits++;});
        return 100*hits/field.values.length;
      });
      labels[index].textContent = "Eşik %" + format(100*threshold) + " · Alt P %" +
        format(coverage[0]) + " · Üst P %" + format(coverage[1]);
      if (linkable) computed.push({key:scenario.compound.key,low:coverage[0],
        high:coverage[1], hours, threshold, measured:Boolean(scenario.measured)});
    });
    document.dispatchEvent(new Event("onco-compound-timeline"));
  }

  ui.coverThreshold.addEventListener("input",showCoverage);

  function clear() {
    revision++;
    computed = [];
    lastRun = null;
    output.replaceChildren();
    clinicalStatus.hidden=true;
    if (compoundVolume) { compoundVolume=null;update(false);drawSurface(); }
    delete readerMain.dataset.reviewScene;
    updateMaskInfo();
    status.textContent = "";
    submit.disabled = false;
    document.dispatchEvent(new Event("onco-compound-timeline"));
  }

  form.addEventListener("change", clear);
  document.addEventListener("onco-imaging-change", clear);
  transportForm.addEventListener("input", clear);

  const demoButton = byId("compoundDemo");

  async function recordsFor(keys) {
    const offline = compoundRecords.filter(row => keys.includes(row.key));
    if (location.protocol !== "http:") return offline;
    try {
      const response = await fetch("/api/compounds", {
        method: "POST", headers: {"Content-Type":"application/json"},
        body: JSON.stringify({keys}), signal: AbortSignal.timeout(11000)
      });
      if (!response.ok) return offline;
      return (await response.json()).compounds;
    } catch {
      return offline;
    }
  }

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const synthetic = event.submitter === demoButton;
    const studyOnly = event.submitter === byId("compoundStudyDemo");
    clear();
    const ticket = revision;
    const keys = fields.map(field => field.value).filter(Boolean);
    if (new Set(keys).size !== keys.length) {
      status.textContent = "Farklı bileşikler seçin.";
      return;
    }
    if (image && mask && !match(image, mask)) {
      status.textContent = "MR ve maske uyumlu olmalı. Bileşik yapıları yine gösterilir.";
    }
    const preview=synthetic?demoVolume():null;
    const validMask=studyOnly?null:preview?preview.mask:
      mask && uploaded.mask && (!image || match(image,mask)) ? mask : null;
    const source = synthetic ? "Sentetik örnek" : readerMain.dataset.exampleSource ||
      (uploaded.mask ? (mask?.origin || "Yüklenen maske") : "Sentetik örnek");
    submit.disabled = true;
    status.textContent = "İlaç bilgileri açılıyor…";
    try {
      const study = currentStudy();
      const records = studyOnly ? compoundRecords.filter(row=>keys.includes(row.key)) : await recordsFor(keys);
      if (ticket !== revision) return;
      const byKey = new Map(records.map(record => [record.key, record]));
      const cards = keys.map(key => {
        const row = byKey.get(key);
        const card = add(output, "article", "");
        add(card, "h3", row.label);
        showClinicalOutcomes(card,row,study);
        const detail = add(card, "details", "");
        add(detail, "summary", "İlaç yapısı ve kimyasal özellikler");
        const img = add(detail, "img", "");
        img.src = "compounds/" + row.CID + ".png";
        img.alt = row.label + " · PubChem iki boyutlu yapı";
        add(detail, "p", row.MolecularFormula + " · " + format(Number(row.MolecularWeight)) + " g/mol");
        add(detail, "p", "Polar yüzey alanı " + (row.TPSA ?? "kayıt yok") +
          " Å² · XLogP " + (row.XLogP ?? "kayıt yok"));
        const link = add(detail, "a", (row.origin || "PubChem kayıtlı") + " · CID " + row.CID);
        link.href = "https://pubchem.ncbi.nlm.nih.gov/compound/" + row.CID;
        return {row, card};
      });
      clinicalStatus.hidden=false;
      clinicalStatus.textContent = "Hasta için hacimsel küçülme tahmini bulunmuyor. Çalışma oranları grup sonuçlarıdır.";
      if (!validMask) {
        status.textContent = studyOnly ? study.population + " · " + study.name : "Yayılım için hizalı bir maske açın veya incelenen taslağı kabul edin.";
        return;
      }
      const conditions = {
        hours: byId("compoundHours").valueAsNumber, loss: fieldNumber("loss"),
        clearance: fieldNumber("clearance"), referenceDiffusion: fieldNumber("diffusion"),
        permeabilities: [fieldNumber("low"), fieldNumber("high")].sort((a,b)=>a-b),
        threshold: normalizedSpreadThreshold(), measured: measuredParameters(), kinetics: kineticsFor(keys,synthetic)
      };
      if (!transportForm.checkValidity() || (!conditions.measured && conditions.permeabilities[0] >= conditions.permeabilities[1])) {
        status.textContent = "Varsayımsal yayılım formundaki katsayıları ve iki farklı geçirgenliği kontrol edin.";
        return;
      }
      const scenarios = simulateCompoundTransport(validMask, cards.map(item=>item.row), conditions, flowInputs());
      const areas = computeBoundaryAreas(validMask,scenarios[0].fields[0].points);
      const coverageLabels = [];
      for (const [index, scenario] of scenarios.entries()) {
        const card = add(cards[index].card,"section","");
        card.className="compoundSpread";
        add(card, "h4", "Taşınım simülasyonu");
        add(card,"p",(scenario.measured?"Girilen ölçüm aralığı":"Ortak senaryo aralığı") +
          " · P " + scenario.range.map(format).join("–") + " mm/sa");
        add(card, "p", conditions.hours + " saatte eşik üstündeki bölge");
        coverageLabels.push(add(card, "p", ""));
        scenario.fields.forEach((field,index)=>{
          const label = scenario.compound.label + " · " + (index ? "yüksek" : "düşük") +
            " geçirgenlik · " + conditions.hours + " saatteki simülasyon";
          const button=add(card,"button",index ? "3B · yüksek geçirgenlik" : "3B · düşük geçirgenlik");
          button.type="button";
          button.onclick=()=>showCompoundVolume(validMask,{...field,areas,label},preview?.image);
        });
        const detail = add(card, "details", "");
        add(detail, "summary", "Simülasyon ayrıntısı");
        if (scenario.measured) add(detail,"p","Girilen ölçüm kaynağı · " + scenario.measured.source);
        add(detail, "p", "Senaryo difüzyonu " + format(scenario.diffusion) + " mm²/sa. Ortalama normalize AUC " +
          scenario.results.map(result=>format(result[1])).join(" / ") + " norm.·sa.");
        if (scenario.results.every(result=>result[2] !== null))
          add(detail,"p","İç bölge AUC " + scenario.results.map(result=>format(result[2])).join(" / ") + " norm.·sa.");
      }
      lastRun = {scenarios,labels:coverageLabels,hours:conditions.hours,source,
        item:validMask,previewImage:preview?.image,areas,
        linkable:!synthetic && !readerMain.dataset.exampleSource && uploaded.mask};
      showCoverage();
      const volume = synthetic
        ? format(measure(validMask).count * voxelVolume(validMask.affine) / 1000) + " mL"
        : ui.volume.textContent;
      status.textContent = source + " · " + volume +
        (conditions.measured ? " · Girilen parametrelerle araştırma simülasyonu." : " · Tüm bileşiklerde aynı P aralığı kullanıldı.");
      if (conditions.measured && scenarios.length>1) {
        const highest = scenarios.find(candidate=>scenarios.every(other=>
          candidate===other || candidate.range[0]>other.range[1]));
        status.textContent += highest
          ? " Bildirilen aralıklarda en yüksek P " + highest.compound.label + " için girildi."
          : " Bildirilen P aralıklarında tek bir bileşik diğerlerinden ayrılmıyor.";
      }
      const timelineLink=add(output,"a","Zaman grafiğini ve vaka sonucunu aç");
      timelineLink.href="#caseOutcome";
      timelineLink.className="timeline-link";
    } catch (error) {
      if (ticket === revision) status.textContent = error.message;
    } finally {
      if (ticket === revision) submit.disabled = false;
    }
  });

  return {snapshot:()=>computed.slice(),timeline:()=>lastRun,clinicalContext:()=>currentStudy() ?
    {study:studyChoice.value,keys:fields.map(field=>field.value).filter(Boolean)} : null};

})();
