import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { StageRuntime } from "./runtime";
import type { CoreClient } from "../core/client";
import type { VoiceInput } from "../audio/voiceInput";
import { useStage } from "../state/stage";

const mockListen = vi.fn();

vi.mock("@tauri-apps/api/event", () => ({
  listen: (...args: any[]) => {
    mockListen(...args);
    return { unsubscribe: vi.fn() };
  },
  emit: vi.fn(),
  emitTo: vi.fn(),
}));

vi.mock("../state/stage", () => ({
  useStage: {
    getState: vi.fn(),
    setState: vi.fn(),
  },
}));

const mockSend = vi.fn();
const mockCore = {
  send: mockSend,
  connected: true,
  inject: vi.fn(),
  connect: vi.fn(),
  close: vi.fn(),
} as unknown as CoreClient;

const mockVoice = {
  pttDown: vi.fn(() => Promise.resolve()),
  pttUp: vi.fn(() => true),
  syncMic: vi.fn(),
  mic: { isOpen: false, close: vi.fn() },
  state: { mode: "ptt", muted: false, open: false, streaming: false, label: "" },
  destroy: vi.fn(),
} as unknown as VoiceInput;

const mockAvatar = {
  setState: vi.fn(),
  setVisemes: vi.fn(),
  setExpression: vi.fn(),
  lookAt: vi.fn(),
  playMotion: vi.fn(),
  hitTest: vi.fn(() => null),
  isBusy: vi.fn(() => false),
  setIdleRendering: vi.fn(),
  update: vi.fn(),
  destroy: vi.fn(),
};

let capturedPttHandler: ((e: { payload: { pressed: boolean } }) => void) | null = null;

beforeEach(() => {
  vi.resetAllMocks();
  capturedPttHandler = null;
  mockListen.mockImplementation((event: string, cb: any) => {
    if (event === "hotkey://ptt") capturedPttHandler = cb;
    return { unsubscribe: vi.fn() };
  });
  (useStage.getState as ReturnType<typeof vi.fn>).mockReturnValue({
    state: "idle",
    setState: vi.fn(),
    setMic: vi.fn(),
    setCaption: vi.fn(),
    setFps: vi.fn(),
    setAudio: vi.fn(),
    mic: { open: false, error: "" },
    debug: false,
  });
  mockSend.mockClear();
  mockVoice.pttUp.mockReturnValue(true);
  mockVoice.pttDown.mockResolvedValue(undefined);
  mockVoice.syncMic.mockClear();
  mockAvatar.setState.mockClear();
  (useStage.getState() as any).setState.mockClear();
  (useStage.getState() as any).setMic.mockClear();
});

afterEach(() => {
  mockListen.mockReset();
});

describe("StageRuntime PTT release", () => {
  it("sets idle on silent PTT release (no audio captured)", () => {
    mockVoice.pttUp.mockReturnValue(false);
    const runtime = new StageRuntime("ws://127.0.0.1:8765/ws");
    (runtime as any).core = mockCore;
    (runtime as any).voice = mockVoice;
    (runtime as any).avatar = mockAvatar;

    runtime.start();
    expect(capturedPttHandler).not.toBeNull();
    capturedPttHandler!({ payload: { pressed: false } });

    expect(mockVoice.pttUp).toHaveBeenCalled();
    expect((useStage.getState() as any).setMic).toHaveBeenCalled();
    expect(mockAvatar.setState).toHaveBeenCalledWith("idle");
    expect((useStage.getState() as any).setState).toHaveBeenCalledWith("idle");
    runtime.destroy();
  });

  it("sets thinking on PTT release when audio was captured", () => {
    mockVoice.pttUp.mockReturnValue(true);
    const runtime = new StageRuntime("ws://127.0.0.1:8765/ws");
    (runtime as any).core = mockCore;
    (runtime as any).voice = mockVoice;
    (runtime as any).avatar = mockAvatar;

    runtime.start();
    capturedPttHandler!({ payload: { pressed: false } });

    expect(mockAvatar.setState).toHaveBeenCalledWith("thinking");
    expect((useStage.getState() as any).setState).toHaveBeenCalledWith("thinking");
    runtime.destroy();
  });

  it("delegates press to pttDown and syncs mic", async () => {
    const runtime = new StageRuntime("ws://127.0.0.1:8765/ws");
    (runtime as any).core = mockCore;
    (runtime as any).voice = mockVoice;
    (runtime as any).avatar = mockAvatar;

    runtime.start();
    capturedPttHandler!({ payload: { pressed: true } });
    await mockVoice.pttDown.mock.results[0].value;

    expect(mockVoice.pttDown).toHaveBeenCalled();
    expect((useStage.getState() as any).setMic).toHaveBeenCalled();
    runtime.destroy();
  });
});
