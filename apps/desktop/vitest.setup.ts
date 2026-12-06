globalThis.window = {
  __TAURI_INTERNALS__: {},
  addEventListener: () => {},
  removeEventListener: () => {},
  setInterval: (...args: Parameters<typeof globalThis.setInterval>) => globalThis.setInterval(...args),
  clearInterval: (...args: Parameters<typeof globalThis.clearInterval>) => globalThis.clearInterval(...args),
} as unknown as Window & typeof globalThis;

globalThis.requestAnimationFrame = (() => 0) as unknown as typeof requestAnimationFrame;
globalThis.cancelAnimationFrame = (() => {}) as unknown as typeof cancelAnimationFrame;

globalThis.AudioContext = class {
  createGain() {
    const gain = { value: 1 };
    return { connect: (target: unknown) => target, gain };
  }
  createAnalyser() {
    return { fftSize: 0, smoothingTimeConstant: 0, connect: () => {} };
  }
};
