"use strict";

function drawLigandOverlay(canvas, data, degrees) {
  const context = canvas.getContext("2d");
  const {width, height} = canvas;
  const points = [...data.reference, ...data.predicted];
  const center = [0, 1, 2].map(axis =>
    points.reduce((sum, point) => sum + point[axis], 0) / points.length);
  const radius = Math.max(...points.map(([x,y,z]) =>
    Math.hypot(x-center[0], y-center[1], z-center[2])));
  const scale = Math.min(width, height) * .42 / radius;
  const angle = degrees * Math.PI / 180;
  function project([x,y,z]) {
    return [width / 2 + ((x-center[0]) * Math.cos(angle) + (z-center[2]) * Math.sin(angle)) * scale,
            height / 2 - (y-center[1]) * scale];
  }
  context.clearRect(0, 0, width, height);
  for (const [coordinates, color, dash] of [
    [data.reference, "#b4f4d0", []], [data.predicted, "#f4a6d8", [5, 4]],
  ]) {
    const mapped = coordinates.map(project);
    context.strokeStyle = color;
    context.lineWidth = 2;
    context.setLineDash(dash);
    context.beginPath();
    for (const [start, end] of data.bonds) {
      context.moveTo(...mapped[start]);
      context.lineTo(...mapped[end]);
    }
    context.stroke();
  }
}

if (typeof document !== "undefined") {
  const canvas = document.getElementById("dockingOverlay");
  const rotation = document.getElementById("dockingRotation");
  const redraw = () => drawLigandOverlay(canvas, dockingPoseData, Number(rotation.value));
  rotation.addEventListener("input", redraw);
  redraw();
}
