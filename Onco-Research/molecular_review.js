"use strict";
const molecularReview=(()=>{
  const diseases={
    lung:["Küçük hücreli dışı akciğer kanseri","non-small cell lung cancer"],
    melanoma:["Melanom","melanoma"],crc:["Kolorektal kanser","colorectal cancer"],
    breast:["Meme kanseri","breast cancer"],brain:["Gliom","glioma"],prostate:["Prostat kanseri","prostate cancer"],
    ovary:["Over kanseri","ovarian cancer"],pancreas:["Pankreas kanseri","pancreatic cancer"],
    renal:["Böbrek kanseri","renal cell carcinoma"],other:["Başka patoloji",""]
  };
  const variants={unknown:"Bilinmiyor / yalnız RNA bolluğu",ex19:"EGFR ekzon 19 delesyonu",l858r:"EGFR L858R",t790m:"EGFR T790M",
    v600e:"BRAF V600E",v600k:"BRAF V600K",other:"Başka değişiklik"};
  const settings={unknown:"Bilinmiyor",early:"Lokalize / ameliyat çevresi",advanced:"İleri veya metastatik · ilk sistemik tedavi",
    later:"Metastatik · bir veya iki şema sonrası progresyon"};
  const studies=[
    ["lung",["ex19","l858r"],"advanced","Osimertinib","FLAURA","NCT02296125","EGFR tirozin kinazını hedefleyen tek ajan."],
    ["lung",["ex19","l858r"],"advanced","Osimertinib + platin ve pemetrekset","FLAURA2","NCT04035486","EGFR hedefli tedaviye kemoterapi eklenmesini inceleyen çalışma."],
    ["lung",["ex19","l858r"],"advanced","Amivantamab + lazertinib","MARIPOSA","NCT04487080","EGFR/MET hedefli antikor ile EGFR inhibitörü kombinasyonu."],
    ["melanoma",["v600e","v600k"],"advanced","Dabrafenib + trametinib","COMBI-d","NCT01584648","BRAF ve MEK basamaklarını birlikte hedefleyen yaklaşım."],
    ["crc",["v600e"],"later","Enkorafenib + setuksimab","BEACON CRC","NCT02928224","BRAF ve EGFR hedefli yaklaşım, daha önce tedavi edilmiş metastatik hastalıkta incelendi."]
  ];
  function match(disease,variant,setting){
    return studies.filter(s=>s[0]===disease&&s[1].includes(variant)&&s[2]===setting).slice(0,3).map(s=>({
      name:s[3],source:s[4],url:"https://clinicaltrials.gov/study/"+s[5],
      what:s[6],why:diseases[disease][0]+" · "+variants[variant]+" · "+settings[setting]+". Çalışma popülasyonuyla bu üç alan eşleşti.",
      check:"Önceki tedaviler, eşlik eden hastalıklar, organ işlevi, olası yan etkiler ve güncel yerel endikasyon onkoloji ekibince ayrıca incelenmelidir."
    }));
  }
  return {diseases,variants,settings,match};
})();
