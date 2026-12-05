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

describe("VoiceInput.pttUp", () => {
  vi.useFakeTimers();

  it("test_pttUp_returns_false_when_no_audio_sent", () => {
    const core = makeCore();
    const voiceInput = new VoiceInput(core, ctx, "ptt");
    (voiceInput as any).streaming = true;

    expect(voiceInput.pttUp()).toBe(false);
    expect(core.send).not.toHaveBeenCalledWith("turn.end", { reason: "push_to_talk" });
  });

  it("test_pttUp_returns_true_and_sends_turn_end_when_audio_sent", () => {
    const core = makeCore();
    const voiceInput = new VoiceInput(core, ctx, "ptt");
    (voiceInput as any).streaming = true;
    (voiceInput as any).send(silentFrame());

    expect(voiceInput.pttUp()).toBe(true);
    expect(core.send).toHaveBeenCalledWith("turn.end", { reason: "push_to_talk" });
  });

  it("test_pttUp_returns_false_when_not_streaming", () => {
    const core = makeCore();
    const voiceInput = new VoiceInput(core, ctx, "ptt");

    expect(voiceInput.pttUp()).toBe(false);
    expect(core.send).not.toHaveBeenCalled();
  });
});
