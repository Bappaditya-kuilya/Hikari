globalThis.window = {};

globalThis.AudioContext = class {
  createGain() {
    return {
      connect: () => {},
      gain: { value: 1 },
    };
  }
  createAnalyser() {
    return { fftSize: 0, smoothingTimeConstant: 0 };
  }
};
