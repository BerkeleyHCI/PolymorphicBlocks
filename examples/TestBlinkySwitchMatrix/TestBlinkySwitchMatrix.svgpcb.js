const board = new PCB();

const sw = SwitchDiodeMatrix_2_3_sw(pt(0.039, 0.039))
// mcu.device
const U1 = board.add(XIAO_RP2040_SMD, {
  translate: pt(1.118, 0.000), rotate: 0,
  id: 'U1'
})
// led.package
const D1 = board.add(LED_0603_1608Metric, {
  translate: pt(1.995, 0.029), rotate: 0,
  id: 'D1'
})
// led.res
const R1 = board.add(R_0603_1608Metric, {
  translate: pt(1.995, 0.126), rotate: 0,
  id: 'R1'
})

board.setNetlist([
  {name: "mcu.gpio.cols_0", pads: [["U1", "8"], ["SW1", "1"], ["SW3", "1"], ["SW5", "1"]]},
  {name: "mcu.gpio.cols_1", pads: [["U1", "9"], ["SW2", "1"], ["SW4", "1"], ["SW6", "1"]]},
  {name: "mcu.gpio.rows_0", pads: [["U1", "11"], ["D2", "1"], ["D3", "1"]]},
  {name: "mcu.gpio.rows_1", pads: [["U1", "10"], ["D4", "1"], ["D5", "1"]]},
  {name: "mcu.gpio.rows_2", pads: [["U1", "5"], ["D6", "1"], ["D7", "1"]]},
  {name: "mcu.gnd", pads: [["U1", "13"], ["R1", "2"]]},
  {name: "mcu.pwr_out", pads: [["U1", "12"]]},
  {name: "mcu.vusb_out", pads: [["U1", "14"]]},
  {name: "led.signal", pads: [["U1", "7"], ["D1", "2"]]},
  {name: "led.package.k", pads: [["D1", "1"], ["R1", "1"]]},
  {name: "sw.sw[0,0].sw.com", pads: [["SW1", "2"], ["D2", "2"]]},
  {name: "sw.sw[1,0].sw.com", pads: [["SW2", "2"], ["D3", "2"]]},
  {name: "sw.sw[0,1].sw.com", pads: [["SW3", "2"], ["D4", "2"]]},
  {name: "sw.sw[1,1].sw.com", pads: [["SW4", "2"], ["D5", "2"]]},
  {name: "sw.sw[0,2].sw.com", pads: [["SW5", "2"], ["D6", "2"]]},
  {name: "sw.sw[1,2].sw.com", pads: [["SW6", "2"], ["D7", "2"]]}
])

const limit0 = pt(-0.07874015748031496, -0.07874015748031496);
const limit1 = pt(2.1718503937007876, 2.1181102362204722);
const xMin = Math.min(limit0[0], limit1[0]);
const xMax = Math.max(limit0[0], limit1[0]);
const yMin = Math.min(limit0[1], limit1[1]);
const yMax = Math.max(limit0[1], limit1[1]);

const filletRadius = 0.1;
const outline = path(
  [(xMin+xMax/2), yMax],
  ["fillet", filletRadius, [xMax, yMax]],
  ["fillet", filletRadius, [xMax, yMin]],
  ["fillet", filletRadius, [xMin, yMin]],
  ["fillet", filletRadius, [xMin, yMax]],
  [(xMin+xMax/2), yMax],
);
board.addShape("outline", outline);

renderPCB({
  pcb: board,
  layerColors: {
    "F.Paste": "#000000ff",
    "F.Mask": "#000000ff",
    "B.Mask": "#000000ff",
    "componentLabels": "#00e5e5e5",
    "outline": "#002d00ff",
    "padLabels": "#ffff99e5",
    "B.Cu": "#ef4e4eff",
    "F.Cu": "#ff8c00cc",
  },
  limits: {
    x: [xMin, xMax],
    y: [yMin, yMax]
  },
  background: "#00000000",
  mmPerUnit: 25.4
})

function SwitchDiodeMatrix_2_3_sw(xy, colSpacing=0.5, rowSpacing=0.5, diodeOffset=[0.25, 0]) {
  // Circuit generator params
  const ncols = 2
  const nrows = 3

  // Global params
  const traceSize = 0.015
  const viaTemplate = via(0.02, 0.035)

  // Return object
  const obj = {
    footprints: {},
    pts: {}
  }

  // Actual generator code
  allColWirePoints = []
  for (let yIndex=0; yIndex < nrows; yIndex++) {
    colWirePoints = []
    rowDiodeVias = []

    for (let xIndex=0; xIndex < ncols; xIndex++) {
      index = yIndex * ncols + xIndex + 1

      buttonPos = [xy[0] + colSpacing * xIndex, xy[1] + rowSpacing * yIndex]
      obj.footprints[`SW${1 + xIndex * nrows + yIndex}`] = button = board.add(
        SW_SPST_SKQG_WithoutStem,
        {
          translate: buttonPos, rotate: 0,
          id: `SW${1 + xIndex * nrows + yIndex}`
        })

      diodePos = [buttonPos[0] + diodeOffset[0], buttonPos[1] + diodeOffset[1]]
      obj[`D${2 + xIndex * nrows + yIndex}`] = diode = board.add(
        D_SOD_323,
        {
          translate: diodePos, rotate: 90,
          id: `D${2 + xIndex * nrows + yIndex}`
        })

      // create stub wire for button -> column common line
      colWirePoint = [buttonPos[0], button.padY("2")]
      board.wire([colWirePoint, button.pad("2")], traceSize, "F.Cu")
      colWirePoints.push(colWirePoint)

      // create wire for button -> diode
      board.wire([button.pad("1"), diode.pad("1")], traceSize, "F.Cu")
      diodeViaPos = [diode.padX("2"), buttonPos[1] + rowSpacing / 2]
      diodeVia = board.add(viaTemplate, {translate: diodeViaPos})
      board.wire([diode.pad("2"), diodeVia.pos], traceSize)

      if (rowDiodeVias.length > 0) {
        board.wire([rowDiodeVias[rowDiodeVias.length - 1].pos, diodeVia.pos], traceSize, "B.Cu")
      }
      rowDiodeVias.push(diodeVia)
    }
    allColWirePoints.push(colWirePoints)
  }

  // Inter-row wiring
  for (let xIndex=0; xIndex < allColWirePoints[0].length; xIndex++) {
    board.wire([
      allColWirePoints[0][xIndex],
      allColWirePoints[allColWirePoints.length - 1][xIndex]
    ], traceSize, "F.Cu")
  }

  return obj
}

