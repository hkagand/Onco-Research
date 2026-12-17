"use strict";
const caseVisit = (() => {
  const get=id=>document.getElementById(id);
  const study="https://pubmed.ncbi.nlm.nih.gov/29501363/";
  const key="https://clinicaltrials.gov/study/NCT03036488";
  const options=[
    {name:"Kemoterapiyle birlikte immünoterapi",what:"Ameliyat öncesinde kemoterapiye pembrolizumab eklenmesi ve ameliyat sonrasında pembrolizumabın sürdürülmesi görüşülür.", why:"KEYNOTE-522, yüksek riskli erken evre üçlü negatif meme kanserinde bu yaklaşımı inceledi.", check:"Bağışıklık sistemini etkileyen hastalıklar ve önceki tedaviler uygunluk değerlendirmesini nasıl etkiliyor?",url:key,source:"KEYNOTE-522"},
    {name:"Karboplatin içeren kemoterapi",what:"Ameliyat öncesinde paklitaksel ve karboplatin, ardından doksorubisin ve siklofosfamid verilen şema görüşülür.",why:"BrighTNess çalışmasında karboplatin içeren kolda ameliyatta tam yanıt daha sık görüldü. Karboplatin eklenen kollarda ağır yan etkiler de daha sıktı.",check:"Olası ek yarar ve kan değerleri üzerindeki yük bu hasta için nasıl dengelenir?",url:study,source:"BrighTNess"},
    {name:"Karboplatin eklenmeyen kemoterapi",what:"Paklitaksel, ardından doksorubisin ve siklofosfamid verilen karşılaştırma şeması görüşülür.",why:"Bu şema BrighTNess’in kontrol koluydu. Çalışma, belirli bir hastada karboplatinin güvenle çıkarılabileceğini göstermez.",check:"Karboplatini dışarıda bırakmayı gerektiren klinik bir neden var mı?",url:study,source:"BrighTNess"}
  ];
  const patientText=new Map([
    ["Osimertinib","Tümörün büyümesinde rol alan EGFR sinyalini hedefleyen tek bir ilaç incelenmiştir."],
    ["Osimertinib + platin ve pemetrekset","Aynı hedefe yönelik ilaca kemoterapi eklenmesi incelenmiştir. Doktorunuz ek yararı ve yan etkileri birlikte değerlendirebilir."],
    ["Amivantamab + lazertinib","Tümörün büyüme sinyallerine iki farklı yoldan etki eden ilaçların birlikte kullanımı incelenmiştir."],
    ["Dabrafenib + trametinib","Tümörün büyüme sinyalinde birbirini izleyen iki basamağı hedefleyen ilaçlar birlikte incelenmiştir."],
    ["Enkorafenib + setuksimab","Daha önce tedavi görmüş hastalarda büyüme sinyalini iki noktadan hedefleyen bir kombinasyon incelenmiştir."]
  ]);
  const manual=Array.from(document.querySelectorAll(".regimen"));
  let rows=[];
  const add=(parent,tag,text)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;};
  const resetSummary=()=>{document.body.classList.remove("visit-patient");get("visitSummary").hidden=true;get("visitPatient").replaceChildren();};
  function refresh(){
    resetSummary();
    get("visitPreview").hidden=!rows.some(r=>r.o || r.title().trim());
  }
  const disease=get("molDisease"),variant=get("molVariant"),setting=get("molSetting");
  for(const [select,opts] of [[disease,{"":"Patoloji seçin",...molecularReview.diseases}],[variant,molecularReview.variants],[setting,molecularReview.settings]]){
    for(const [key,value] of Object.entries(opts)){const opt=document.createElement("option");opt.value=key;opt.textContent=Array.isArray(value)?value[0]:value;select.append(opt);}
  }
  let epoch=0;
  const local=location.protocol==="http:"&&location.hostname==="127.0.0.1";
  function refreshSources(){
    epoch++;get("molResults").replaceChildren();get("molStatus").textContent="";
    const term=molecularReview.diseases[disease.value]?.[1]||"";
    const gene=({ex19:"EGFR exon 19 deletion",l858r:"EGFR L858R",t790m:"EGFR T790M",v600e:"BRAF V600E",v600k:"BRAF V600K"})[variant.value]||"";
    get("molPub").href="https://pubmed.ncbi.nlm.nih.gov/"+(term?"?term="+encodeURIComponent([term,gene,"therapy"].filter(Boolean).join(" AND ")):"");
    get("molTrials").href="https://clinicaltrials.gov/search?"+new URLSearchParams({cond:term,term:gene});
    get("molFetch").disabled=!term||!local;
    if(!local)get("molStatus").textContent="Dosya modunda aramayı yukarıdaki bağlantılardan açabilirsiniz.";
  }
  get("molFetch").onclick=async()=>{
    const ticket=++epoch;get("molResults").replaceChildren();get("molStatus").textContent="Kayıtlar aranıyor…";
    try{
      const response=await fetch("/api/trials",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({disease:disease.value,variant:variant.value})});
      if(!response.ok)throw Error();const data=await response.json();if(ticket!==epoch)return;
      get("molStatus").textContent=data.results.length?"Arama kayıtları · kişisel uygunluk değerlendirmesi yapılmadı.":"Bu aramada kayıt bulunamadı.";
      for(const item of data.results){const p=add(get("molResults"),"p","");const a=add(p,"a",item.title);a.href="https://clinicaltrials.gov/study/"+item.id;a.target="_blank";a.rel="noopener";}
    }catch{if(ticket===epoch)get("molStatus").textContent="Canlı kayıt servisine ulaşılamadı. Arama bağlantısını kullanabilirsiniz.";}
  };

  function render(){
    document.dispatchEvent(new Event("onco-molecular-change"));
    const mode=get("visitContext").value;
    get("visitCards").replaceChildren(); rows=[];
    get("visitHint").textContent=mode==="tnbc"?"İki çalışmada incelenen üç yaklaşım gösteriliyor. Çalışmalar farklı hasta grupları kullandı. Kişisel yarar veya yan etki sıralaması doğrulanmadı.":mode==="other"?"Bu bağlam için doğrulanmış otomatik senaryo seçimi yok. Ekip olarak değerlendirdiğiniz en fazla üç seçeneği ekleyebilirsiniz.":"";
    get("molecularFields").hidden=mode!=="molecular";refreshSources();
    const matched=mode==="molecular"?molecularReview.match(disease.value,variant.value,setting.value):[];
    if(mode==="molecular"){
      get("visitHint").textContent=!disease.value?"Önce patoloji bulgusunu seçin. MR’da görülen yer primer tümörü tek başına tanımlamaz.":
        matched.length?matched.length+" çalışma temelli yaklaşım eşleşti. Sıra, kişisel etkinlik veya güvenlilik sırası değildir.":
        "Bu bilgilerle yerel katalogda tam eşleşme yok. Yayın aramasını kullanabilir veya ekibinizin seçeneklerini kaydedebilirsiniz.";
    }
    if(mode)for(let i=0;i<(mode==="molecular"?matched.length:3);i++){
      const o=mode==="tnbc"?options[i]:mode==="molecular"?matched[i]:null;
      const card=add(get("visitCards"),"article","");
      let title;
      if(o){
        add(card,"h2",o.name);add(card,"p",o.what);
        const detail=add(card,"details","");add(detail,"summary","Kanıt ve görüşülecek soru");add(detail,"p",o.why);add(detail,"p",o.check);
        const link=add(detail,"a",o.source);link.href=o.url;
        if(mode==="tnbc" && i>0){add(detail,"p","RNA verisi bulunan BrighTNess alt grubunda karboplatinli kolda 69/122, kontrol kolunda 40/123 tam yanıt görüldü. Gen skoru ek faydayı kişiye göre ayırt edemedi.");}
        title=()=>o.name;
      }else{
        const label=add(card,"label","Tedavi seçeneği "+(i+1));const name=add(label,"input","");name.maxLength=160;name.value=manual[i].value;
        name.oninput=()=>{manual[i].value=name.value;manual[i].dispatchEvent(new Event("input",{bubbles:true}));refresh();};
        title=()=>name.value;
      }
      rows.push({title,o});
    }
    refresh();
  }
  let demo=false;
  function entry(clearDemo=true){
    if(clearDemo)demo=false;
    resetSummary();rows=[];get("visitCards").replaceChildren();
    get("compactResults").hidden=true;get("compactEntry").hidden=false;
    get("molecularFields").hidden=get("visitContext").value!=="molecular";
    updateRunButton();
    document.dispatchEvent(new Event("onco-molecular-change"));
    refreshSources();
  }
  function availableFiles(){
    const scan=readCaseImaging(), rna=drugPanel.snapshot();
    const sourceMR=!scan.loading && scan.image==="loaded" && !readerMain.dataset.exampleSource;
    return {
      sourceMR,
      mr: sourceMR && scan.mask==="loaded" && scan.alignment==="aligned" && scan.volume!=="—",
      rna: rna.cell_line===0 && (rna.matched_genes>0 || ["TUBB","TOP1","HDAC1","HDAC2","EGFR","BRAF"].some(gene=>Object.hasOwn(rna,gene)))
    };
  }
  function updateRunButton(){
    const files = availableFiles();
    get("compactRun").disabled = get("visitContext").value === "molecular" &&
      !disease.value && !files.sourceMR && !files.rna;
  }
  function fileState(){
    const files=availableFiles();
    get("fileState").textContent=[files.mr?"MR ve maske hazır":files.sourceMR?"MR açık · görüntü incelemesi":"Hasta MR serisi bekleniyor",files.rna?"Hasta RNA profili açık":"Hasta RNA profili bekleniyor"].join(" · ");
    get("linkFilesLabel").hidden=!files.sourceMR && !files.rna;
    updateRunButton();
  }
  function findings(){
    if(demo)return "Örnek vaka yalnızca rapor bilgilerini kullanır.";
    const files=availableFiles(), linked=get("linkFiles").checked, parts=[];
    if(linked && files.mr){
      parts.push("MR’da işaretlenen bölge "+ui.volume.textContent+". Üç yöndeki boyutu "+ui.extent.textContent+". Bölge, kendisini çevreleyen kutunun %"+ui.extent.dataset.fill+" kadarını dolduruyor.");
      if(mask.origin)parts.push("Maske kaynağı: "+mask.origin+".");
    }
    if(linked && files.sourceMR && !files.mr) {
      parts.push(globalThis.readImagingReview?.().text || "MR açıldı. Vaka sonucu ekranında görüntü incelemesini takip edin.");
    }
    if(linked && files.rna)parts.push("Yüklenen RNA dosyasında araştırma panelinden "+drugPanel.snapshot().matched_genes+" gen bulundu.");
    if(!parts.length)parts.push("Bu sonuca hasta MR ölçümü veya RNA dosyası bağlanmadı.");
    else parts.push("Bu bulgular vaka özetine dahil edildi. Tedaviler arasındaki yarar farkına etkileri bilinmiyor.");
    return parts.join(" ");
  }
  const caseRna = get("caseRnaFile");
  caseRna.addEventListener("change", async () => {
    const file = caseRna.files[0];
    if (!file) return;
    caseRna.disabled = true;
    try {
      await drugPanel.loadFile(file, "patient");
    } catch (error) {
      get("fileState").textContent = error.message;
    } finally {
      caseRna.disabled = false;
      caseRna.value = "";
    }
  });
  function display(){
    render();
    const mode=get("visitContext").value;
    get("caseFindings").textContent=findings();
    get("compactCase").textContent=(demo?"Örnek vaka · ":"")+(mode==="molecular"?
      disease.value ? [disease,variant,setting].map(x=>x.selectedOptions[0].textContent).join(" · ") : "Tanı bilgisi girilmedi":get("visitContext").selectedOptions[0].textContent);
    get("compactHeading").textContent=mode==="other"?"Ekibin görüşeceği seçenekler":rows.length?rows.length+" tedavi senaryosu":"Eşleşen senaryo bulunamadı";
    if(rows.length && mode!=="other")get("visitHint").textContent="Kartlar çalışma bağlamına göre eşleşir. Kişisel yarar veya yan etki sırası hesaplanmadı.";
    get("compactSearch").hidden=mode!=="molecular";
    get("compactEntry").hidden=true;get("compactResults").hidden=false;
  }
  for(const select of [get("visitContext"),disease,variant,setting])select.onchange=()=>{get("linkFiles").checked=false;entry();};
  get("compactEdit").onclick=()=>entry(false);
  get("compactRun").onclick=()=>{
    display();
    get("goalReview").click();
  };
  get("compactExample").onclick=()=>{demo=true;get("linkFiles").checked=false;get("visitContext").value="molecular";disease.value="lung";variant.value="l858r";setting.value="advanced";display();};
  get("visitPreview").onclick=()=>{
    const wrap=get("visitPatient");wrap.replaceChildren();
    add(wrap,"p",get("compactCase").textContent);add(wrap,"p",findings());
    for(const r of rows.filter(r=>r.title().trim())){
      add(wrap,"h3",r.title());
      if(r.o)add(wrap,"p",patientText.get(r.title()) || r.o.what);
    }
    add(wrap,"p","Bu özet, hekiminizle görüşeceğiniz seçenekleri içerir. Tedavi ve doz kararı görüşmede ayrıca değerlendirilir.");
    document.body.classList.add("visit-patient");get("visitSummary").hidden=false;get("visitSummary").scrollIntoView({block:"start"});
  };
  get("visitBack").onclick=()=>{resetSummary();get("visitPreview").focus();};
  window.addEventListener("hashchange",resetSummary);
  get("visitPrint").onclick=()=>window.print();
  function inputs(){
    const s=readCaseImaging(),r=drugPanel.snapshot();
    get("visitInputs").textContent=(s.alignment==="aligned"?"Açık maskeden hacim: "+s.volume+" ("+(s.mask==="synthetic"?"sentetik örnek":mask?.origin||readerMain.dataset.exampleSource||"yüklenen dosya")+"). ":"Eşleşmiş MR ölçümü yok. ")+
      (r.matched_genes!==undefined?(r.cell_line?"Hücre hattı RNA profili":"Hasta olarak bildirilen RNA profili")+" açık. ":"RNA profili yüklenmedi. ")+
      "Görüntü ve RNA modeli bireysel tedavi faydasını veya toksisiteyi doğrulamadığı için kart sırasını değiştirmez.";
  }
  get("visitEvidence").addEventListener("toggle",inputs);
  function invalidate(event){
    if(event.type!=="onco-transport-change"){
      get("linkFiles").checked=false;
      fileState();
      if(!get("compactResults").hidden && !demo)entry();
    }
    refresh();inputs();
  }
  for(const ev of ["onco-imaging-change","onco-rna-change","onco-transport-change"])document.addEventListener(ev,invalidate);
  manual.forEach((field,i)=>field.addEventListener("input",()=>{
    if(get("visitContext").value!=="other"||!rows[i])return;
    const input=get("visitCards").children[i].querySelector('input');if(input.value!==field.value){input.value=field.value;refresh();}
  }));
  entry();inputs();fileState();
  return {
    snapshot() {
      const active = !get("compactResults").hidden;
      return {
        context: active ? get("compactCase").textContent : "",
        demo,
        linked: !demo && get("linkFiles").checked,
        options: active ? rows.filter(row=>row.o).map(({o})=>{
          return {name:o.name, source:o.source, url:o.url};
        }) : []
      };
    }
  };
})();
