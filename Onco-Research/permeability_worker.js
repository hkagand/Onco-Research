"use strict";
importScripts("porous_transport.js","permeability_fit.js");
self.onmessage=({data:{item,args,observed,error,flow,validation}})=>{
  try {
    self.postMessage({result:calibratePermeability(item,args,observed,error,flow,validation)});
  } catch (exception) {
    self.postMessage({error:exception.message});
  }
};
