"use strict";
(() => {
  const byId = id=>document.getElementById(id);
  const panel = byId("proteinWorkspace");
  const canvas = byId("proteinViewer");
  const choice = byId("proteinChoice");
  const overlay = byId("proteinDocking");
  const note = byId("proteinNote");
  const sequence = byId("proteinSequence");
  const geneChoice = byId("proteinGene");
  const status = byId("sequenceStatus");
  const sources = byId("sequenceSources");
  const referenceList = byId("proteinReferences");
  const variantView = byId("showProteinVariant");
  const predictedFile=byId("predictedProteinFile"), predictedStatus=byId("predictedProteinStatus");
  const predictedToggle=byId("togglePredictedProtein");
  let viewer, ligand, mutation, request = 0;
  let prediction=null, showPrediction=false, uploadVersion=0;

  function clearPrediction() {
    uploadVersion++;
    prediction=null;
    showPrediction=false;
    predictedFile.value="";
    predictedToggle.hidden=true;
    predictedStatus.textContent="";
  }

  predictedFile.addEventListener("change",async()=>{
    const file=predictedFile.files[0];
    clearPrediction();
    if(!file){renderWhenOpen();return;}
    const ticket=uploadVersion;
    try{
      if(file.size>8*1024*1024)throw Error("PDB dosyası en fazla 8 MiB olabilir.");
      const expected=readProteinSequence(sequence.value);
      const pdb=await file.text();
      if(ticket!==uploadVersion)return;
      const chain=matchingProteinChain(pdb,expected);
      prediction={pdb,chain};
      showPrediction=true;
      predictedToggle.hidden=false;
      predictedStatus.textContent="Yapıdaki "+(chain.trim()||"adsız")+" zinciri, girilen diziyle tam eşleşti.";
    }catch(error){
      if(ticket!==uploadVersion)return;
      predictedStatus.textContent=error.message;
    }
    renderWhenOpen();
  });
  predictedToggle.onclick=()=>{
    if(!prediction)return;
    showPrediction=!showPrediction;
    renderWhenOpen();
  };

  function add(parent, tag, label) {
    const node = document.createElement(tag);
    node.textContent = label;
    parent.append(node);
    return node;
  }

  function choose(row) {
    if (!proteinStructures.some(candidate => candidate.id===row.id)) return;
    choice.value = row.id;
    choice.dispatchEvent(new Event("change"));
  }

  function compare(isExample) {
    sources.replaceChildren();
    const gene = geneChoice.value;
    const ref = oncoProteinSequences[gene];
    try {
      const changes = proteinSubstitutions(sequence.value,ref.sequence);
      const variant = changes.length === 1 ? changes[0].toLowerCase() : "";
      const matches = proteinStructures.filter(row => variant && row.gene===gene && row.variant===variant);
      status.textContent = (isExample ? "Örnek dizi · " : "Girilen dizi · ") + gene + " · " +
        (changes.length ? changes.slice(0,6).join(", ") + (changes.length>6?" ve diğerleri. ":". ") :
          "Kanonik referansla aynı. ") +
        (matches.length ? matches.length + " deneysel varyant kaydı eşleşti." : "Bu diziye uygun varyant kaydı katalogda bulunamadı.");
      const source = add(sources,"a","UniProt " + ref.accession);
      source.href = "https://www.uniprot.org/uniprotkb/" + ref.accession + "/entry";
      for (const row of matches) {
        sources.append(" ");
        const button = add(sources,"button",row.name + " · " + row.id);
        button.type = "button";
        button.className = "quiet";
        button.onclick = () => choose(row);
      }
      if (matches.length) choose(matches[0]);
    } catch(error) {
      status.textContent = error.message;
    }
  }

  for (const control of [sequence,geneChoice]) control.addEventListener("input",()=>{
    clearPrediction();
    status.textContent = "";
    sources.replaceChildren();
    renderWhenOpen();
  });
  byId("compareProtein").onclick = () => compare(false);
  byId("exampleProtein").onclick = () => {
    clearPrediction();
    geneChoice.value="EGFR";
    const ref = oncoProteinSequences.EGFR.sequence;
    sequence.value=ref.slice(0,789)+"M"+ref.slice(790);
    compare(true);
  };
  byId("lookupProtein").onclick = async () => {
    const gene=selected().gene;
    const ticket=++request;
    let rows=proteinStructures.filter(row=>row.gene===gene);
    if (location.protocol==="http:") {
      referenceList.hidden=false;
      referenceList.replaceChildren();
      add(referenceList,"li","Kayıtlar getiriliyor…");
      try {
        const response=await fetch("/api/protein-references", {
          method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({gene}),signal:AbortSignal.timeout(10000)
        });
        if(response.ok) rows=(await response.json()).references;
      } catch {
        // Bundled experimental reference coordinates remain accessible offline.
      }
    }
    if(ticket!==request) return;
    referenceList.replaceChildren();
    referenceList.hidden=false;
    for (const row of rows) {
      const li=add(referenceList,"li","");
      const button=add(li,"button",row.name);
      button.type="button";
      button.className="quiet";
      button.onclick=()=>choose(row);
      li.append(" ");
      add(li,"a",row.id+" · RCSB").href=row.source||"https://www.rcsb.org/structure/"+row.id;
    }
  };

  proteinStructures.forEach(row=>choice.add(new Option(row.name,row.id)));

  function selected() {
    return proteinStructures.find(row=>row.id===choice.value);
  }

  function showRNA() {
    const {gene} = selected();
    const sample = drugPanel.snapshot();
    const value = sample[gene];
    byId("proteinRNA").textContent = !Number.isFinite(value)
      ? gene+" için açık RNA profili kaydı bulunmuyor."
      : gene+" RNA ifadesi "+format(value)+" log₂(TPM+1) · "+(sample.cell_line ? "hücre hattı" : "yüklenen tümör RNA profili")+
        ". Deneysel hedef yapısı referans olarak gösteriliyor.";
  }

  function render() {
    const row = selected();
    const uploadedPrediction=showPrediction && prediction;
    byId("proteinReferenceDetails").hidden=Boolean(uploadedPrediction);
    byId("proteinPocket").disabled=Boolean(uploadedPrediction);
    predictedToggle.textContent=uploadedPrediction?"Deneysel komplekse dön":"Tahmini yapıyı göster";
    const source = byId("proteinSource");
    source.href = "https://www.rcsb.org/structure/"+row.id;
    source.textContent = row.id+" · RCSB kaydı";
    byId("proteinPDB").href = "docking/structures/"+row.id+".pdb";
    overlay.disabled = Boolean(uploadedPrediction) || row.id!=="6WVR";
    variantView.hidden=Boolean(uploadedPrediction) || !row.variantResidue;
    showRNA();
    const contacts = row.contacts.map(([name,distance])=>name+" "+format(distance)+" Å");
    byId("proteinContacts").textContent = "Deneysel pozun 4 Å çevresindeki en yakın kalıntılar · "+contacts.join(" · ");
    note.textContent = uploadedPrediction
      ? "Yüklenen tahmini yapı. İlaç pozu için deneysel kompleksi açın."
      : row.context;
    try {
      viewer ||= $3Dmol.createViewer(canvas,{backgroundColor:"#0d1924"});
      viewer.removeAllModels();
      if (uploadedPrediction) {
        const model=viewer.addModel(prediction.pdb,"pdb",{keepH:false});
        const chain={model:model.getID(),chain:prediction.chain.trim()};
        viewer.setStyle(chain,{cartoon:{color:"#65988e"}});
        viewer.resize();
        viewer.zoomTo(chain);
        viewer.render();
        return;
      }
      const model = viewer.addModel(row.pdb,"pdb",{keepH:false});
      ligand = {resn:row.ligand,chain:row.chain,model:model.getID()};
      viewer.setStyle({model:model.getID()},{cartoon:{color:"#65988e"}});
      viewer.addStyle(ligand,{stick:{color:"#f7cc72",radius:.25}});
      const near = {within:{distance:4,sel:ligand},hetflag:false};
      viewer.addStyle(near,{stick:{color:"#bbc9cc",radius:.12}});
      mutation=row.variantResidue?{model:model.getID(),chain:row.chain,resi:row.variantResidue}:null;
      if(row.covalentResidue) viewer.addStyle({model:model.getID(),chain:row.chain,resi:row.covalentResidue},{stick:{color:"#91caff",radius:.24}});
      if(mutation) viewer.addStyle(mutation,{stick:{color:"#d8a5f3",radius:.24}});
      if (row.id==="4LXZ") viewer.addStyle({resn:"ZN"},{sphere:{color:"#c3a8ff",radius:.65}});
      if (overlay.checked && row.id==="6WVR") {
        const pose = viewer.addModel(paclitaxelDockedSdf,"sdf");
        viewer.setStyle({model:pose.getID()},{stick:{color:"#ed8dcc",radius:.17}});
        note.textContent += " Altın deneysel poz, pembe kayıtlı docking pozu.";
      }
      viewer.resize();
      viewer.zoomTo(ligand);
      viewer.zoom(.65);
      viewer.render();
    } catch {
      note.textContent += " Yerel 3B görünüm açılamadı. RCSB kaydından yapıyı inceleyebilirsiniz.";
    }
  }

  function renderWhenOpen() {
    if (panel.open) requestAnimationFrame(render);
  }

  panel.addEventListener("toggle",renderWhenOpen);
  choice.addEventListener("change",()=>{
    request++;
    showPrediction=false;
    referenceList.hidden=true;
    renderWhenOpen();
  });
  document.addEventListener("onco-open-protein-reference",event=>choose({id:event.detail}));
  variantView.onclick=()=>{
    if(!viewer||!mutation) return;
    viewer.zoomTo({or:[ligand,mutation]}); viewer.zoom(.65); viewer.render();
  };
  overlay.addEventListener("change",renderWhenOpen);
  document.addEventListener("onco-rna-change",showRNA);
  byId("proteinPocket").onclick = () => {
    if (!viewer) return;
    viewer.zoomTo(ligand);viewer.zoom(.65);viewer.render();
  };
  byId("proteinWhole").onclick = () => {
    if (!viewer) return;
    viewer.zoomTo();viewer.render();
  };
  renderWhenOpen();
})();
