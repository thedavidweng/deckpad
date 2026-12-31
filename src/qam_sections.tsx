import { ButtonItem, ConfirmModal, Field, PanelSection, PanelSectionRow, showModal } from "@decky/ui";
import { ReactNode, useEffect, useState } from "react";
import {
  ControllerModeState,
  PairedHost,
  PairingState,
  connectedHostName,
  disconnectHost,
  forgetHost,
  setPairingMode,
  allowReconnect,
} from "./backend";
import { openControllerScreen } from "./controller_screen";
import { CONNECTED_DETAIL, DISCONNECTED_LABEL, RECONNECT_BLOCKED_DETAIL, RECONNECT_HINT } from "./status_copy";

// The backend reports the time left when the state changes; count down locally in between.
export function useCountdown(secondsLeft: number | null): number | null {
  const [left, setLeft] = useState(secondsLeft);

  useEffect(() => {
    setLeft(secondsLeft);
    if (secondsLeft === null) return;
    const started = Date.now();
    const timer = setInterval(() => {
      setLeft(Math.max(0, secondsLeft - Math.floor((Date.now() - started) / 1000)));
    }, 1000);
    return () => clearInterval(timer);
  }, [secondsLeft]);

  return left;
}

export function formatDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, "0")}`;
}

export type Request = (operation: () => Promise<unknown>) => Promise<void>;

export function StatusRow({ label, description }: { label: ReactNode; description?: ReactNode }) {
  return (
    <PanelSectionRow>
      <Field label={label} description={description} focusable />
    </PanelSectionRow>
  );
}

export function ActionRow({
  label,
  description,
  onClick,
}: {
  label: ReactNode;
  description?: string;
  onClick: () => void;
}) {
  return (
    <PanelSectionRow>
      <ButtonItem layout="below" description={description} onClick={onClick}>
        {label}
      </ButtonItem>
    </PanelSectionRow>
  );
}

export function PairingRows({ pairing, request }: { pairing: PairingState; request: Request }) {
  const left = useCountdown(pairing.seconds_left);
  const deckName = pairing.name ?? "this Deck";
  const hostName = pairing.host?.name ?? "the other device";

  const cancel = <ActionRow label="Cancel Pairing" onClick={() => request(() => setPairingMode(false))} />;
  const start = (label: string, description?: string) => (
    <ActionRow label={label} description={description} onClick={() => request(() => setPairingMode(true))} />
  );

  switch (pairing.status) {
    case "discoverable":
      return (
        <>
          <StatusRow
            label="Waiting for a device to pair…"
            description={
              <>
                {`On the other device, open its Bluetooth settings and select "${deckName}".`}
                {left !== null && (
                  <>
                    {" Pairing ends in "}
                    {/* Fixed-width digits so the line does not shift every second. */}
                    <span style={{ fontVariantNumeric: "tabular-nums" }}>{formatDuration(left)}</span>.
                  </>
                )}
              </>
            }
          />
          {cancel}
        </>
      );
    case "pairing":
      return (
        <>
          <StatusRow label={`Pairing with ${hostName}…`} description={`If ${hostName} asks to confirm, accept it there.`} />
          {cancel}
        </>
      );
    case "paired":
      return (
        <>
          <StatusRow
            label={`Paired with ${hostName}`}
            description={`${hostName} now lists this Deck as a game controller.`}
          />
          {start("Pair Another Device")}
        </>
      );
    case "failed":
      return (
        <>
          <StatusRow label={pairing.error?.title ?? "Pairing did not finish"} description={pairing.error?.message} />
          {start("Try Again")}
        </>
      );
    default:
      return start("Pair a Device", "Make this Deck visible in another device's Bluetooth settings.");
  }
}

export function ConnectionRows({
  state,
  names,
  screenOpen,
  request,
}: {
  state: ControllerModeState;
  names: Map<string, string>;
  screenOpen: boolean;
  request: Request;
}) {
  switch (state.connection) {
    case "connected":
      return (
        <>
          <StatusRow
            label={`Connected to ${connectedHostName(state.hosts, names) ?? "a paired device"}`}
            description={CONNECTED_DETAIL}
          />
          {!screenOpen && (
            <ActionRow
              label="Open Controller Screen"
              description="A full-screen view that keeps Steam on this Deck from reacting to your presses."
              onClick={openControllerScreen}
            />
          )}
        </>
      );
    case "waiting":
      return <StatusRow label="Waiting for a paired device" description={RECONNECT_HINT} />;
    case "paused":
      return (
        <>
          <StatusRow label={DISCONNECTED_LABEL} description={RECONNECT_BLOCKED_DETAIL} />
          <ActionRow label="Allow Reconnecting" onClick={() => request(allowReconnect)} />
        </>
      );
    default:
      return null;
  }
}

export function PairedHostRows({
  state,
  names,
  request,
}: {
  state: ControllerModeState;
  names: Map<string, string>;
  request: Request;
}) {
  if (state.hosts.length === 0) return null;

  const confirmForget = (host: PairedHost) => {
    const name = names.get(host.address) ?? "this device";
    showModal(
      <ConfirmModal
        strTitle={`Forget ${name}?`}
        strDescription={
          `${name} will need to pair again to use this Deck as a controller. ` +
          `Also remove this Deck from ${name}'s Bluetooth settings.`
        }
        strOKButtonText="Forget"
        bDestructiveWarning
        onOK={() => request(() => forgetHost(host.address))}
      />,
    );
  };

  return (
    <PanelSection title="Paired Devices">
      {state.hosts.map((host) => (
        <PanelSectionRow key={host.address}>
          <Field
            label={names.get(host.address)}
            description={host.connected ? "Connected" : "Not connected"}
            focusable
          />
          {host.connected && (
            <ButtonItem layout="below" onClick={() => request(() => disconnectHost(host.address))}>
              Disconnect
            </ButtonItem>
          )}
          <ButtonItem layout="below" onClick={() => confirmForget(host)}>
            Forget
          </ButtonItem>
        </PanelSectionRow>
      ))}
    </PanelSection>
  );
}
