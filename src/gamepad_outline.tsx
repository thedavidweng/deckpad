import { IconsModule } from "@decky/ui";
import { FC } from "react";
import { GamepadPreview } from "./backend";

// The "gamepad" icon from Font Awesome Free 5 (CC BY 4.0, https://fontawesome.com/license/free).
export function GamepadIcon({ size = "1em" }: { size?: number | string }) {
  return (
    <svg viewBox="0 0 640 512" width={size} height={size} fill="currentColor">
      <path d="M480.07 96H160a160 160 0 1 0 114.24 272h91.52A160 160 0 1 0 480.07 96zM248 268a12 12 0 0 1-12 12h-52v52a12 12 0 0 1-12 12h-24a12 12 0 0 1-12-12v-52H84a12 12 0 0 1-12-12v-24a12 12 0 0 1 12-12h52v-52a12 12 0 0 1 12-12h24a12 12 0 0 1 12 12v52h52a12 12 0 0 1 12 12zm216 76a40 40 0 1 1 40-40 40 40 0 0 1-40 40zm64-96a40 40 0 1 1 40-40 40 40 0 0 1-40 40z" />
    </svg>
  );
}

// Steam's own Xbox controller drawing, from the icons module its Test Device Inputs page uses. It is
// not part of Decky's API, so the screen falls back to a plain icon if Steam renames it.
const XboxOutline: FC<Record<string, unknown>> | undefined = IconsModule?.XboxOneControllerFrontOutline;

// Below this a trigger counts as released, as Steam's own trigger glyphs do for resting noise.
const TRIGGER_LIT = 0.05;

const WIDTH = 360;
// The drawing's viewBox is 999 x 701.
const HEIGHT = Math.round((WIDTH * 701) / 999);

// Shared empty set so a report with no held buttons does not allocate one per frame.
const EMPTY_HELD = new Set<string>();

const PREVIEW_STYLE = { display: "flex", flexDirection: "column", alignItems: "center", gap: "8px" } as const;
const XBOX_STYLE = { color: "#dcdedf" } as const;
const TRIGGERS_STYLE = { display: "flex", gap: "24px", fontSize: "14px", opacity: 0.8 } as const;
const TRIGGER_ROW_STYLE = { display: "flex", alignItems: "center", gap: "8px" } as const;
const TRIGGER_TRACK_STYLE = {
  width: "120px",
  height: "8px",
  borderRadius: "4px",
  background: "rgba(255,255,255,0.15)",
} as const;
const TRIGGER_FILL_STYLE = {
  height: "100%",
  borderRadius: "4px",
  background: "#1a9fff",
} as const;

export function GamepadOutline({ report }: { report: GamepadPreview | null }) {
  if (!XboxOutline) return <GamepadIcon size={72} />;
  const held = report?.buttons.length ? new Set(report.buttons) : EMPTY_HELD;
  const lt = report?.left_trigger ?? 0;
  const rt = report?.right_trigger ?? 0;
  return (
    <div style={PREVIEW_STYLE}>
      <XboxOutline
        width={WIDTH}
        height={HEIGHT}
        style={XBOX_STYLE}
        highlightSouth={held.has("a")}
        highlightEast={held.has("b")}
        highlightWest={held.has("x")}
        highlightNorth={held.has("y")}
        highlightLeftBumper={held.has("lb")}
        highlightRightBumper={held.has("rb")}
        highlightLeftTrigger={lt > TRIGGER_LIT}
        highlightRightTrigger={rt > TRIGGER_LIT}
        highlightSelect={held.has("view")}
        highlightStart={held.has("menu")}
        highlightGuide={held.has("guide")}
        hasCaptureButton
        highlightCapture={held.has("share")}
        highlightLeftStick={held.has("l3")}
        highlightRightStick={held.has("r3")}
        highlightDPadUp={held.has("dpad_up")}
        highlightDPadDown={held.has("dpad_down")}
        highlightDPadLeft={held.has("dpad_left")}
        highlightDPadRight={held.has("dpad_right")}
        leftJoystickX={report?.left_stick[0] ?? 0}
        leftJoystickY={report?.left_stick[1] ?? 0}
        rightJoystickX={report?.right_stick[0] ?? 0}
        rightJoystickY={report?.right_stick[1] ?? 0}
      />
      <div style={TRIGGERS_STYLE}>
        <TriggerBar label="LT" value={lt} />
        <TriggerBar label="RT" value={rt} />
      </div>
    </div>
  );
}

// The drawing only lights a trigger on or off; the bar shows how far it is pulled.
function TriggerBar({ label, value }: { label: string; value: number }) {
  return (
    <div style={TRIGGER_ROW_STYLE}>
      <span>{label}</span>
      <div style={TRIGGER_TRACK_STYLE}>
        <div
          style={{ ...TRIGGER_FILL_STYLE, width: `${Math.round(value * 100)}%` }}
        />
      </div>
    </div>
  );
}
