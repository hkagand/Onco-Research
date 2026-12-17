"use strict";
const drugPanel = (() => {
  const m = fourDrugModel;
  const get = id => document.getElementById(id);
  const refs = [
    ["Tübülin • mikrotübül", "TUBB", "6WVR · deneysel mikrotübül", "https://www.rcsb.org/structure/6WVR"],
    ["Topoizomeraz I–DNA kompleksi", "TOP1", "NCI · irinotekanın aktif metaboliti SN-38", "https://www.cancer.gov/publications/dictionaries/cancer-drug/def/irinotecan-hydrochloride"],
    ["DNA’ya bağlanma", null, "NCI · daktinomisin", "https://www.cancer.gov/publications/dictionaries/cancer-drug/def/dactinomycin"],
    ["Histon deasetilazlar", "HDAC1", "NCI · romidepsin", "https://www.cancer.gov/publications/dictionaries/cancer-drug/def/romidepsin"]
  ];
  let request = 0, snapshot = {};
  const format = x => x.toLocaleString("tr-TR",{maximumFractionDigits:4});
  function predict(values) {
    if(values.length!==m.genes.length || values.some(v=>!Number.isFinite(v)||v<0)) throw Error("RNA ölçeği veya panel eksik.");
    const scaled=values.map((v,i)=>(v-m.mean[i])/m.scale[i]);
    return m.coef.map((row,d)=>m.intercept[d]+row.reduce((sum,w,i)=>sum+w*scaled[i],0));
  }
  function parse(text) {
    const rows=text.trim().replace(/^\uFEFF/,"").split(/\r?\n/);
    const sep=rows[0].includes("\t")?"\t":",";
    if(rows.shift().trim().toLowerCase()!==["gene","log2_tpm1"].join(sep)) throw Error("Başlık gene,log2_tpm1 olmalı.");
    const genes=new Map();
    for(const [i,line] of rows.entries()) {
      const fields=line.split(sep).map(v=>v.trim());
      if(fields.length!==2 || !/^[A-Za-z0-9_.-]+$/.test(fields[0]) || !fields[1] || !Number.isFinite(Number(fields[1])) || Number(fields[1])<0 || genes.has(fields[0])) throw Error("Geçersiz veya tekrarlı kayıt, satır "+(i+2));
      genes.set(fields[0],Number(fields[1]));
    }
    if(!genes.size) throw Error("Dosyada gen kaydı bulunamadı.");
    return genes;
  }
  function reset() {snapshot={};document.dispatchEvent(new Event("onco-rna-change"));request++; get("drugOutput").replaceChildren(); get("drugFile").value="";}
  function line(parent,tag,text){const node=document.createElement(tag);node.textContent=text;parent.append(node);return node;}
  function link(parent,title,url){const a=line(parent,"a",title);a.href=url;a.target="_blank";a.rel="noopener noreferrer";return a;}
  function report(genes,mode,label) {
    const out=get("drugOutput");out.replaceChildren();
    const missing=m.genes.filter(g=>!genes.has(g));
    snapshot={matched_genes:m.genes.length-missing.length,cell_line:Number(mode==="line")};
    for (const gene of ["TUBB", "TOP1", "HDAC1", "HDAC2", "EGFR", "BRAF"]) {
      if (genes.has(gene)) snapshot[gene] = genes.get(gene);
    }
    line(out,"h3",label);
    line(out,"p","RNA paneli: "+(m.genes.length-missing.length)+"/"+m.genes.length+" gen. Ölçek: log₂(TPM+1).");
    if(mode==="line" && !missing.length){
      const scores=predict(m.genes.map(g=>genes.get(g)));
      ["auc_paclitaxel","auc_sn38","auc_dactinomycin","auc_romidepsin"].forEach((key,i)=>snapshot[key]=scores[i]);
      line(out,"h4","Hücre hattında tahmini duyarlılık sırası");
      const ordered=scores.map((v,i)=>({v,i})).sort((a,b)=>a.v-b.v);
      const list=document.createElement("ol");out.append(list);
      for(const {v,i} of ordered) line(list,"li",m.drugs[i]+" · tahmini canlılık AUC "+format(v));
      line(out,"p","Düşük AUC, ortak deney doz aralığında daha az canlılık öngörür. İlk üç sıra laboratuvar hipotezidir. Bu skor tedavi başarı yüzdesi veya toksisite ölçümü değildir.");
    } else if(mode==="line") line(out,"p","Hücre hattı tahmini için eksik genler: "+missing.slice(0,8).join(", ")+(missing.length>8?" …":""));
    else line(out,"p","Hasta örneği: gen kapsamı ve hedef transkriptleri incelenebilir. Klinik ilaç sıralaması ve hasta toksisitesi doğrulanmamıştır.");
    const state=readCaseImaging();
    line(out,"p",state.alignment==="aligned"&&!state.loading?"Ayrı görüntü ölçümü: "+state.volume+"; görüntü eksenlerindeki kutu "+ui.extent.textContent+". MR ve RNA’nın aynı kişiye ait olduğu doğrulanmadı.":"Eşleşmiş MR ve maske ölçümü yok.");
    line(out,"h4","İlaç hedefi ve güncel yayınlar");
    refs.forEach(([target,gene,title,url],i)=>{
      const p=line(out,"p",m.drugs[i]+" · "+target+". "+(gene?(genes.has(gene)?gene+" RNA: "+format(genes.get(gene))+". ":gene+" bu dosyada yok. "):"Bu mekanizma için tek bir protein atanmadı. "));
      link(p,title,url);p.append(" · ");link(p,"PubMed’de ara","https://pubmed.ncbi.nlm.nih.gov/?term="+encodeURIComponent(m.drugs[i]+" AND (response OR toxicity)"));
      if(location.protocol==="http:" && location.hostname==="127.0.0.1"){
        const search=line(p,"button","Yayınları burada getir"); search.type="button";
        search.onclick=async()=>{
          search.disabled=true;
          const results=line(p,"span"," Taranıyor…");
          try{
            const response=await fetch("/api/papers",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({drug:m.drugs[i]})});
            if(!response.ok)throw Error();
            const data=await response.json();
            results.textContent=data.papers.length?" ":" PubMed kimlikli kayıt bulunamadı.";
            for(const item of data.papers){link(results,item.title,"https://pubmed.ncbi.nlm.nih.gov/"+item.pmid+"/");results.append(" · ");}
          }catch{results.textContent=" Canlı tarama yapılamadı. PubMed bağlantısını kullanabilirsiniz.";}
          search.remove();
        };
      }
    });
    document.dispatchEvent(new Event("onco-rna-change"));
    line(out,"p","RNA bolluğu proteinin amino asit dizisini, izoformunu veya hastadaki üç boyutlu yapısını belirlemez. Kaynak bağlantıları referans hedefleri gösterir.");
  }
  get("drugDemo").onclick=()=>{reset();report(new Map(m.genes.map((g,i)=>[g,m.demo[i]])),"line","Ayrılmış DepMap örneği · "+m.demo_id);};
  get("drugType").onchange=reset;
  async function loadFile(file, mode) {
    snapshot = {};
    const ticket = ++request;
    document.dispatchEvent(new Event("onco-rna-change"));
    get("drugOutput").replaceChildren();
    if (!file) return;
    try {
      if (file.size > 8 * 1024 * 1024) throw Error("Tek örnek için en fazla 8 MB yükleyin.");
      const genes = parse(await file.text());
      if (ticket !== request) return;
      report(genes, mode, mode==="line" ? "Yüklenen hücre hattı RNA profili" : "Yüklenen hasta RNA profili");
    } catch (error) {
      if (ticket !== request) return;
      get("drugOutput").textContent = error.message;
      throw error;
    }
  }
  get("drugFile").onchange = event => {
    loadFile(event.target.files[0], get("drugType").value).catch(() => {});
  };
  document.addEventListener("onco-new-image", reset);
  return {predict,parse,loadFile,snapshot:()=>({...snapshot}),open(){get("drugWorkspace").open=true;get("drugWorkspace").scrollIntoView();}};
})();
