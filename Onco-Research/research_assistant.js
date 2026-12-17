"use strict";
(() => {
  const el = id => document.getElementById(id);
  const panel = el("askResearch");
  let answer = el("askAnswer");
  const online = location.protocol === "http:" && location.hostname === "127.0.0.1";
  const labels = {geometry:"MR’da ne ölçüldü?", multi_drug:"Dört ilacı karşılaştır", cell_lines:"Paklitaksel deneyi ne gösterdi?",
    clinical:"RNA ne kattı?", benefit:"Kime karboplatin eklenmeli?", literature:"İlgili yayınları bul"};
  const f = n => n.toLocaleString("tr-TR", {maximumFractionDigits:3});
  let version = 0;
  function clear() { version++; el("askAnswer").replaceChildren(); el("goalAnswer").replaceChildren(); }
  function place() {
    const page = readerMain.dataset.view;
    const target = page === "assistant" ? el("assistantWorkspace") :
      page === "home" ? el("simpleHome") : page === "tools" ? el("clinicalPanel") : el("readerHead");
    target.append(panel);
    if (page === "assistant") panel.open=true;
  }
  function card(title, text, source, href) {
    const box = document.createElement("article");
    const heading = document.createElement("h3"), p = document.createElement("p");
    heading.textContent = title; p.textContent = text;
    box.append(heading,p);
    if (source) {
      const link = document.createElement("a"); link.textContent = source; link.href = href; box.append(link);
    }
    answer.append(box);
  }
  async function api(path, body) {
    const response = await fetch("/api/" + path, {method:"POST", headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    if (!response.headers.get("content-type")?.includes("application/json")) throw Error("Asistan sunucusunu python3 research_server.py ile açın.");
    const data = await response.json();
    if (!response.ok) throw Error(data.error || "Servise ulaşılamadı.");
    return data;
  }
  async function show(name, ticket) {
    const r = studyResults;
    if (name === "multi_drug") { drugPanel.open(); } else if (name === "geometry") {
      const state = readCaseImaging();
      if (state.loading || state.alignment !== "aligned" || !mask || !image || !measure(mask).count) {
        card("MR ölçümü bekleniyor","Hacim için aynı seriden bir MR ve pozitif alan içeren, fiziksel konumu uyumlu bir maske açın.","MR ve maskeyi aç","#myfiles");
      } else {
        const volume = measure(mask).count * voxelVolume(mask.affine) / 1000;
        const source = !uploaded.mask ? "Sentetik örnek" : (mask.origin || readerMain.dataset.exampleSource || "Ekranda açık MR ve maske");
        card("İşaretli bölgenin hacmi",source + " · " + f(volume) + " mL. Hesap maskede işaretlenen hacmi ölçer. İlaç konsantrasyonu için ayrı ölçüm gerekir.");
      }
    } else if (name === "clinical") {
      card("Meme kanserinde tedavi yanıtı",r.n+" hastanın "+r.responses+"’inde tam yanıt görüldü. RNA eklenince sıralama ölçüsü "+f(r.scores.clinical.auroc)+"’den "+f(r.scores.clinical_plus_rnaseq.auroc)+"’e çıktı. Olasılık hatası da arttı. Bu grup sonucu açık MR’ın sahibine özel bir tahmin sağlamaz.","GSE123845 · dış test kaydı","clinical_validation/gse123845_transfer.json");
    } else if (name === "benefit") {
      card("Bireysel ilaç seçimi doğrulanmadı",r.trialN+" katılımcının randomize karşılaştırmasında gen skoru, karboplatinden ek fayda görecek kişileri belirlemede ortalama tedavi farkını geçemedi.","BrighTNess · karşılaştırma kaydı","clinical_validation/gse164458_signature.json");
    } else if (name === "cell_lines") {
      card("Hücre hattı deneyi","GDSC2 ilaç yanıtı ve DepMap gen ifadeleriyle eğitilen model, CTRPv2’de 398 hücre hattını paklitaksel duyarlılığına göre sıraladı. Sıra korelasyonu RNA ile "+f(r.cell.ridge)+", yalnız doku kökeniyle "+f(r.cell.lineage_only)+".","CTRPv2 · kayıtlı dış test","external_test/ctrp_metrics.csv");
    } else if (name === "literature") {
      card("Başlangıç yayını","Meme MR’ı ve neoadjuvan tedavi üzerine bir dijital ikiz çalışması (2025). Bu bağlantı pakette kayıtlıdır.","Wu ve ark. · PubMed","https://pubmed.ncbi.nlm.nih.gov/40195521/");
      if (!online) return;
      try {
        const {papers} = await api("papers",{});
        if(ticket !== version) return;
        if (!papers.length) card("Güncel tarama","Bu sorguda PubMed kimlikli kayıt bulunamadı.");
        for(const item of papers) card("Europe PMC arama sonucu",item.title,"PubMed kaydını aç","https://pubmed.ncbi.nlm.nih.gov/"+item.pmid+"/");
      } catch(e) { if(ticket === version) card("Canlı tarama tamamlanamadı",e.message); }
    }
  }
  for (const [key,label] of Object.entries(labels)) {
    const button = document.createElement("button");
    button.type="button"; button.textContent=label;
    button.onclick=()=>{clear(); answer = el("askAnswer"); show(key,version);};
    el("askChoices").append(button);
  }
  el("askMode").textContent=online ? "Hazır sorular araçları doğrudan açar. Serbest soru için yerel dil modeli gerekir. Soru ve sayısal ölçümler yerel modelde işlenir." : "Çevrimdışı · Hazır sorular çalışır. Serbest soru için paket içindeki asistan başlatma kılavuzunu kullanın.";
  el("askGo").disabled=!online;
  el("goalReview").onclick=()=>{
    answer = el("goalAnswer");
    el("askText").value="Bu vakada küçülme, yanıt süresi, toplam tedavi süresi ve yan etkiler için hangi kanıtlar var?";
    if(online)ask(true);else card("Yerel model gerekli","Paketi açıp Vaka_Asistanini_Ac.command dosyasını çalıştırın.");
    el("compactResults").scrollIntoView({block:"start"});
  };
  el("askGo").onclick=()=>ask(false);
  async function ask(goalReview){
    answer = el(goalReview ? "goalAnswer" : "askAnswer");
    if (goalReview && el("linkFiles").checked && !readerMain.dataset.exampleSource &&
        uploaded.image && uploaded.mask && readCaseImaging().alignment === "aligned" &&
        !readBindingTransportSnapshot()) {
      transportForm.requestSubmit();
    }
    clear(); const ticket=version, question=el("askText").value.trim();
    if(!question) return card("Soru bekleniyor","Ölçüm veya araştırma sonucuyla ilgili bir soru yazın.");
    answer.textContent="Yerel model araç seçiyor…";
    try {
      const context={rna:drugPanel.snapshot()};
      const clinicalOutcomes=compoundWorkspace.clinicalContext();
      if (clinicalOutcomes) context.clinical_outcomes=clinicalOutcomes;
      const scenarios = compoundWorkspace.snapshot();
      if (scenarios.length && (!goalReview || el("linkFiles").checked)) context.compound_transport = scenarios;
      if(el("visitContext").value==="molecular")context.molecular_trials={disease:el("molDisease").value,variant:el("molVariant").value,setting:el("molSetting").value};
      const state=readCaseImaging();
      if(!state.loading && state.alignment==="aligned" && mask){
        const region=measure(mask);
        if(region.count){
          const sizes=region.hi.map((n,j)=>n-region.lo[j]+1);
          context.geometry={volume_ml:region.count*voxelVolume(mask.affine)/1000,box_fill:region.count/sizes.reduce((a,b)=>a*b,1)};
          context.geometry.voxel_count = region.count;
          context.geometry.voxel_volume_mm3 = voxelVolume(mask.affine);
          context.geometry.box_voxel_count = sizes.reduce((a,b)=>a*b,1);
          context.geometry.synthetic=Number(!uploaded.mask);
          context.geometry.reviewed_candidate=Number(Boolean(mask.origin));
          ["center_x_mm","center_y_mm","center_z_mm"].forEach((k,j)=>context.geometry[k]=mask.affine[j][3]+mask.affine[j].slice(0,3).reduce((sum,c,i)=>sum+c*region.sum[i]/region.count,0));
          ["extent_x_mm","extent_y_mm","extent_z_mm"].forEach((k,j)=>context.geometry[k]=sizes[j]*Math.hypot(...mask.affine.map(row=>row[j])));
        }
      }
      const transport=readBindingTransportSnapshot();
      if(transport && transport.fields.length===2){
        context.transport={...transport.physics[0],...transport.parameters,hours:transport.hours,assumed_mean_occupancy_A:summarizeOccupancy(transport.fields[0],1,1).mean,assumed_mean_occupancy_B:summarizeOccupancy(transport.fields[1],1,1).mean};
      }
      if(goalReview){
        context.goal_review=true;
        if(!el("linkFiles").checked){
          delete context.geometry;delete context.rna;delete context.transport;delete context.compound_transport;
        }
        if(readerMain.dataset.exampleSource || !uploaded.mask || !uploaded.image){
          delete context.geometry;delete context.transport;delete context.compound_transport;
        }
        if(context.rna?.cell_line)delete context.rna;
      }
      const data=await api("answer",{question,context});
      if(ticket!==version)return;
      answer.replaceChildren();
      if(goalReview){
        const outcome=data.records.find(r=>r.title==="Kemoterapi hedefleri");
        if(outcome)card(outcome.title,outcome.text);
      }
      for(const point of data.answer){
        const source=data.records.find(r=>r.id===point.id);
        if(source && !(goalReview && source.title==="Kemoterapi hedefleri"))card(source.title,point.text,source.source?source.origin+" · "+source.id:"",source.source);
      }
      if(!data.answer.length)card("Destekli yanıt üretilemedi","Soruyu daraltabilir veya doğrudan bir araç seçebilirsiniz.");
      card("Araştırma kapsamı",data.limit+" "+data.status);
      if (data.records.length) {
        const details = document.createElement("details");
        const title = document.createElement("summary");
        title.textContent = "Araç kayıtları ve kaynaklar";
        details.append(title);
        for (const record of data.records) {
          const paragraph = document.createElement("p");
          paragraph.textContent = record.title + " · " + record.text;
          if (record.source) {
            const link = document.createElement("a");
            link.href = record.source;
            link.textContent = " Kaynağı aç";
            paragraph.append(link);
          }
          details.append(paragraph);
        }
        answer.append(details);
      }
    } catch(e){if(ticket === version){answer.replaceChildren();card("Serbest soru tamamlanamadı",e.message);}}
  };
  place();
  window.addEventListener("hashchange",place);
  document.addEventListener("onco-imaging-change",clear);
  document.addEventListener("onco-molecular-change",clear);
  document.addEventListener("onco-rna-change",clear);
  document.addEventListener("onco-transport-change",clear);
  el("askText").addEventListener("input",clear);
})();
