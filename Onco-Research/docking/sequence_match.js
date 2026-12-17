"use strict";

function readProteinSequence(input) {
  const lines = input.trim().split(/\r?\n/);
  if (lines[0].startsWith(">")) lines.shift();
  const sequence = lines.join("").replace(/\s/g,"").toUpperCase();
  if (!/^[ACDEFGHIKLMNPQRSTVWY]+$/.test(sequence))
    throw Error("Tek bir doğrulanmış amino asit dizisi girin. FASTA başlığı isteğe bağlıdır.");
  return sequence;
}

function proteinSubstitutions(input, reference) {
  const sequence=readProteinSequence(input);
  if (sequence.length !== reference.length)
    throw Error("Dizi uzunluğu kanonik proteinden farklı. Bu karşılaştırma amino asit ikamelerini inceler.");
  const changes = [];
  for (let i=0; i<reference.length; i++) {
    if (sequence[i] !== reference[i]) changes.push(reference[i] + (i+1) + sequence[i]);
  }
  return changes;
}

function matchingProteinChain(pdb, expected) {
  const residues = {ALA:"A",ARG:"R",ASN:"N",ASP:"D",CYS:"C",GLU:"E",GLN:"Q",GLY:"G",
    HIS:"H",ILE:"I",LEU:"L",LYS:"K",MET:"M",PHE:"F",PRO:"P",SER:"S",THR:"T",TRP:"W",TYR:"Y",VAL:"V"};
  const chains=new Map();
  for(const line of pdb.split(/\r?\n/)){
    if (line.startsWith("ENDMDL")) break;
    if (!line.startsWith("ATOM  ") || line.slice(12,16).trim()!=="CA") continue;
    const id=line[21]||" ";
    if (!chains.has(id)) chains.set(id,new Map());
    const chain=chains.get(id), index=line.slice(22,27);
    if(!chain.has(index)) chain.set(index,residues[line.slice(17,20)]??"X");
  }
  for(const [id,chain] of chains) if([...chain.values()].join("")===expected)return id;
  throw Error("PDB’de girilen amino asit dizisiyle tam eşleşen bir zincir bulunamadı.");
}
