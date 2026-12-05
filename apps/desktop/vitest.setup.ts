globalThis.window = {};

globalThis.AudioContext = class {
  createGain() {
    return { gain: { value: 1 } };
  }
  createAnalyser() {
    return { fftSize: 0, smoothingTimeConstant: 0 };
  }
};
