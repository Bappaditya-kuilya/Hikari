globalThis.window = {};

globalThis.AudioContext = class {
  createGain() {
    return { gain: { connect: () => {}, value: 1 } };
  }
  createAnalyser() {
    return { fftSize: 0, smoothingTimeConstant: 0 };
  }
};
