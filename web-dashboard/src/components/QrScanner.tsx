// Webcam QR code scanner for node auto-provisioning
"use client";

import jsQR from "jsqr";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { provisionQrNode, QrProvisionPayload } from "@/lib/api";

interface QrScannerProps {
  onProvisioned: () => void;
}

const SAMPLE_KITCHEN_PAYLOAD: QrProvisionPayload = {
  node_id: "node_kitchen",
  mac_address: "A0:B1:C2:D3:E4:01",
  room: "kitchen",
  name: "Kitchen",
  sensors: ["temperature", "humidity", "motion"],
  devices: { fan: false, led: false },
};

export default function QrScanner({ onProvisioned }: QrScannerProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number | null>(null);
  const titleId = useId();

  const [isOpen, setIsOpen] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [jsonText, setJsonText] = useState<string>(
    JSON.stringify(SAMPLE_KITCHEN_PAYLOAD, null, 2)
  );
  const [submitting, setSubmitting] = useState(false);

  const stopCamera = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCameraActive(false);
  }, []);

  const submitPayloadText = useCallback(
    async (raw: string) => {
      setErrorMsg("");
      setStatusMsg("");
      setSubmitting(true);
      try {
        const parsed = JSON.parse(raw) as QrProvisionPayload;
        if (!parsed.node_id || !parsed.mac_address || !parsed.room) {
          throw new Error("QR JSON must include node_id, mac_address, and room.");
        }
        const roomState = await provisionQrNode(parsed);
        setStatusMsg(
          `Provisioned '${roomState.name}' (${roomState.node_id}) and updated TinyRAG FAISS KB!`
        );
        onProvisioned();
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to provision node");
      } finally {
        setSubmitting(false);
      }
    },
    [onProvisioned]
  );

  const startCamera = useCallback(async () => {
    setErrorMsg("");
    setStatusMsg("Starting webcam QR scanner...");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraActive(true);
      setStatusMsg("Point a node QR code at the camera...");

      const scanFrame = () => {
        const video = videoRef.current;
        const canvas = canvasRef.current;
        if (video && canvas && video.readyState === video.HAVE_ENOUGH_DATA) {
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
          const ctx = canvas.getContext("2d", { willReadFrequently: true });
          if (ctx) {
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
            const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
            const code = jsQR(imgData.data, imgData.width, imgData.height);
            if (code?.data) {
              setJsonText(code.data);
              stopCamera();
              void submitPayloadText(code.data);
              return;
            }
          }
        }
        rafRef.current = requestAnimationFrame(scanFrame);
      };
      rafRef.current = requestAnimationFrame(scanFrame);
    } catch {
      setStatusMsg("");
      setErrorMsg(
        "Webcam unavailable or permission denied. Upload a QR image (docs/qr_codes/) or paste JSON below."
      );
    }
  }, [stopCamera, submitPayloadText]);

  const handleFileUpload = async (file: File | undefined) => {
    if (!file) return;
    setErrorMsg("");
    setStatusMsg("");
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      try {
        const canvas = canvasRef.current;
        if (!canvas) return;
        canvas.width = img.width;
        canvas.height = img.height;
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        if (!ctx) return;
        ctx.drawImage(img, 0, 0);
        const imgData = ctx.getImageData(0, 0, img.width, img.height);
        const code = jsQR(imgData.data, imgData.width, imgData.height);
        if (!code?.data) {
          setErrorMsg("No valid QR code found in the uploaded image.");
          return;
        }
        setJsonText(code.data);
        void submitPayloadText(code.data);
      } finally {
        URL.revokeObjectURL(url);
      }
    };
    img.src = url;
  };

  // Fallback light-dismiss for browsers without native dialog closedBy support (e.g., Safari)
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    const onClose = () => {
      stopCamera();
      setIsOpen(false);
    };
    dialog.addEventListener("close", onClose);

    if (!("closedBy" in HTMLDialogElement.prototype)) {
      const outside = (e: PointerEvent) => {
        const r = dialog.getBoundingClientRect();
        return (
          e.clientX < r.left ||
          e.clientX > r.right ||
          e.clientY < r.top ||
          e.clientY > r.bottom
        );
      };
      let pressedOutside = false;
      const onDown = (e: PointerEvent) => {
        pressedOutside = outside(e);
      };
      const onUp = (e: PointerEvent) => {
        if (pressedOutside && outside(e)) dialog.close();
      };
      dialog.addEventListener("pointerdown", onDown);
      dialog.addEventListener("pointerup", onUp);
      return () => {
        dialog.removeEventListener("close", onClose);
        dialog.removeEventListener("pointerdown", onDown);
        dialog.removeEventListener("pointerup", onUp);
      };
    }

    return () => {
      dialog.removeEventListener("close", onClose);
    };
  }, [stopCamera]);

  const openModal = () => {
    setErrorMsg("");
    setStatusMsg("");
    setIsOpen(true);
    dialogRef.current?.showModal();
  };

  return (
    <>
      <button type="button" className="btn btn-primary" onClick={openModal}>
        Scan QR / Add Node
      </button>

      <dialog
        ref={dialogRef}
        className="qr-dialog"
        aria-labelledby={titleId}
        {...({ closedby: "any" } as Record<string, string>)}
      >
        <div className="dialog-header">
          <h1 id={titleId}>Provision YoloUNO Node</h1>
          <button
            type="button"
            className="btn"
            autoFocus
            onClick={() => dialogRef.current?.close()}
          >
            Close
          </button>
        </div>

        <div style={{ display: "grid", gap: "0.85rem" }}>
          <video ref={videoRef} className="qr-video" muted playsInline />
          <canvas ref={canvasRef} className="qr-canvas-hidden" />

          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
            {!cameraActive ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={startCamera}
                disabled={!isOpen}
              >
                Start Webcam Scanner
              </button>
            ) : (
              <button type="button" className="btn" onClick={stopCamera}>
                Stop Webcam
              </button>
            )}

            <label className="btn" style={{ cursor: "pointer" }}>
              Upload QR PNG
              <input
                type="file"
                accept="image/*"
                style={{ display: "none" }}
                onChange={(e) => void handleFileUpload(e.target.files?.[0])}
              />
            </label>

            <button
              type="button"
              className="btn"
              onClick={() =>
                setJsonText(JSON.stringify(SAMPLE_KITCHEN_PAYLOAD, null, 2))
              }
            >
              Load Sample Kitchen JSON
            </button>
          </div>

          <label style={{ display: "grid", gap: "0.35rem", fontSize: "0.82rem" }}>
            QR Payload JSON
            <textarea
              className="qr-textarea"
              value={jsonText}
              onChange={(e) => setJsonText(e.target.value)}
            />
          </label>

          <button
            type="button"
            className="btn btn-primary"
            disabled={submitting}
            onClick={() => void submitPayloadText(jsonText)}
          >
            {submitting ? "Provisioning..." : "Provision Node"}
          </button>

          {statusMsg && (
            <div style={{ color: "#86efac", fontSize: "0.84rem" }}>
              {statusMsg}
            </div>
          )}
          {errorMsg && (
            <div style={{ color: "#fca5a5", fontSize: "0.84rem" }}>
              {errorMsg}
            </div>
          )}
        </div>
      </dialog>
    </>
  );
}
