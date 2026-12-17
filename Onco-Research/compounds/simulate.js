"use strict";

function simulateCompoundTransport(mask, compounds, conditions, flow) {
  const {hours, loss, clearance, permeabilities, referenceDiffusion, threshold} = conditions;
  const grid = prepareTransport(mask);
  const intervals = Math.min(16, Math.max(4, Math.floor(7_200_000/(4*compounds.length*grid.points.length))-1));
  const mean = values => values.reduce((sum,value)=>sum+value,0)/values.length;
  return compounds.map(compound => {
    const weight = Number(compound.MolecularWeight);
    if (!(weight > 0 && Number.isFinite(weight))) throw Error("Molekül ağırlığı kaydı eksik.");
    // Equal-density spheres: radius is proportional to the cube root of mass.
    const measured = conditions.measured?.get(compound.key);
    const diffusion = measured?.diffusion ?? referenceDiffusion * Math.cbrt(500 / weight);
    const range = measured ? [measured.low,measured.high] : permeabilities;
    const kinetic = conditions.kinetics?.get(compound.key);
    const coverage = [], fields = [], timeline = [[],[]];
    const results = solveTransport(grid, diffusion, loss, clearance, hours, range,
      (points, auc, index, field) => {
        let reached = 0;
        for (const concentration of field) if (concentration >= threshold) reached++;
        coverage[index] = 100 * reached / points.length;
        fields[index] = {points,values:field};
      }, undefined, flow, {intervals,kinetic,capture(side,index,time,free,bound,target,core) {
        timeline[side][index] = {
          time, free: Float32Array.from(free),
          occupied: bound ? Float32Array.from(bound, value=>value/target) : null,
          mean: mean(free),
          core: core.length ? core.reduce((sum,i)=>sum+free[i],0)/core.length : null,
          occupancy: bound ? mean(bound)/target : null
        };
      }});
    return {compound, diffusion, coverage, results, fields, timeline, range, measured, kinetic};
  });
}

function summarizeTimeline(frames, threshold) {
  if (frames[0].core === null) return {arrival:null, duration:null, activeAtEnd:false};
  let arrival = null, duration = 0;
  for(let i=1;i<frames.length;i++){
    const a=frames[i-1], b=frames[i], width=b.time-a.time;
    if(a.core>=threshold && b.core>=threshold) duration+=width;
    else if(a.core<threshold && b.core>=threshold){
      const crossing=width*(threshold-a.core)/(b.core-a.core);
      arrival ??= a.time+crossing;
      duration+=width-crossing;
    } else if(a.core>=threshold && b.core<threshold) {
      duration+=width*(a.core-threshold)/(a.core-b.core);
    }
  }
  return {arrival,duration,activeAtEnd:frames.at(-1).core>=threshold};
}
