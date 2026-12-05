import { describe, expect, it, vi } from "vitest";
import type { CoreClient } from "../core/client";
import { type MicFrame, VoiceInput } from "./voiceInput";

const ctx = {} as unknown as AudioContext;

function makeCore(): CoreClient {
  return { send: vi.fn() } as unknown as CoreClient;
}

function silentFrame(): MicFrame {
  return { pcm: new Int16Array(320), rms: 0 };
}

// Test access type that exposes VoiceInput's private members
type VoiceInputTestAccess = VoiceInput & {
  streaming: boolean;
  send: (frame: MicFrame) => void;
};

describe("VoiceInput.pttUp", () => {
  vi.useFakeTimers();

  it("returns false when no audio sent", () => {
    const core = makeCore();
    const voiceInput = new VoiceInput(core, ctx, "ptt") as unknown as VoiceInputTestAccess;
    voiceInput.streaming = true;

    expect(voiceInput.pttUp()).toBe(false);
    expect(core.send).not.toHaveBeenCalledWith("turn.end", { reason: "push_to_talk" });
  });

  it("returns true and sends turn.end when audio sent", () => {
    const core = makeCore();
    const voiceInput = new VoiceInput(core, ctx, "ptt") as unknown as VoiceInputTestAccess;
    voiceInput.streaming = true;
    voiceInput.send(silentFrame());

    expect(voiceInput.pttUp()).toBe(true);
    expect(core.send).toHaveBeenCalledWith("turn.end", { reason: "push_to_talk" });
  });

  it("returns false when not streaming", () => {
    const core = makeCore();
    const voiceInput = new VoiceInput(core, ctx, "ptt");

    expect(voiceInput.pttUp()).toBe(false);
    expect(core.send).not.toHaveBeenCalled();
  });
});
