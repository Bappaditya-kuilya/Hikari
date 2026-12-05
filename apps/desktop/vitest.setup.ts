import { vi } from "vitest";

vi.stubGlobal("window", {});
vi.stubGlobal("AudioContext", class {
  createGain() {
    return { gain: { value: 1 } };
  }
});
