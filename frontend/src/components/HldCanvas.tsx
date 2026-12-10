import React, { useState, useRef, useCallback, useEffect } from 'react';
import { Excalidraw, convertToExcalidrawElements, exportToBlob } from '@excalidraw/excalidraw';
import { SystemDesignPalette } from './SystemDesignPalette';

interface HldCanvasProps {
  onElementsChange?: (summary: string) => void;
  onSnapshotChange?: (pngBase64: string | null) => void;
}

const SNAPSHOT_INTERVAL_MS = 5000;

export const HldCanvas: React.FC<HldCanvasProps> = ({ onElementsChange, onSnapshotChange }) => {
  const [excalidrawAPI, setExcalidrawAPI] = useState<any>(null);
  const elementCounterRef = useRef(1);
  const debounceTimerRef = useRef<any>(null);
  const isDirtyRef = useRef(false);
  const onSnapshotChangeRef = useRef(onSnapshotChange);

  useEffect(() => {
    onSnapshotChangeRef.current = onSnapshotChange;
  }, [onSnapshotChange]);

  const captureSnapshot = useCallback(async () => {
    if (!excalidrawAPI || !onSnapshotChangeRef.current) return;
    const elements = excalidrawAPI.getSceneElements() || [];
    const active = elements.filter((el: any) => !el.isDeleted);
    if (active.length === 0) {
      onSnapshotChangeRef.current(null);
      return;
    }

    try {
      const appState = excalidrawAPI.getAppState();
      const files = excalidrawAPI.getFiles?.() || {};
      const blob = await exportToBlob({
        elements: active,
        appState: {
          ...appState,
          exportBackground: true,
          viewBackgroundColor: '#121212',
          exportWithDarkMode: true
        },
        files,
        mimeType: 'image/png',
        maxWidthOrHeight: 1280
      });

      const base64: string = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onloadend = () => {
          const res = typeof reader.result === 'string' ? reader.result : '';
          const commaIdx = res.indexOf(',');
          resolve(commaIdx >= 0 ? res.slice(commaIdx + 1) : res);
        };
        reader.onerror = reject;
        reader.readAsDataURL(blob);
      });

      if (base64) {
        onSnapshotChangeRef.current(base64);
      }
    } catch (err) {
      console.warn('Failed to export whiteboard PNG snapshot:', err);
    }
  }, [excalidrawAPI]);

  // Periodically export a PNG snapshot whenever the whiteboard has changed
  useEffect(() => {
    if (!excalidrawAPI) return;
    const timer = setInterval(() => {
      if (isDirtyRef.current) {
        isDirtyRef.current = false;
        captureSnapshot();
      }
    }, SNAPSHOT_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [excalidrawAPI, captureSnapshot]);

  // Summarize canvas elements and graph topology for AI interviewer context
  const handleSceneChange = useCallback(
    (elements: readonly any[]) => {
      isDirtyRef.current = true;
      if (!onElementsChange) return;

      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }

      debounceTimerRef.current = setTimeout(() => {
        const active = elements.filter((el) => !el.isDeleted);
        if (active.length === 0) {
          onElementsChange('Whiteboard is currently empty.');
          return;
        }

        const textMap = new Map<string, string>();
        active.forEach((el) => {
          if (el.type === 'text') {
            if (el.containerId) textMap.set(el.containerId, el.text.replace(/\n/g, ' '));
            textMap.set(el.id, el.text.replace(/\n/g, ' '));
          }
        });

        const rectNodes = active.filter(
          (el) => el.type === 'rectangle' || el.type === 'ellipse' || el.type === 'diamond'
        );
        const arrowNodes = active.filter((el) => el.type === 'arrow' || el.type === 'line');

        const nodeLabelMap = new Map<string, string>();
        rectNodes.forEach((node) => {
          const label = textMap.get(node.id) || node.name || 'Component';
          nodeLabelMap.set(node.id, label);
        });

        const connections: string[] = [];
        arrowNodes.forEach((arrow) => {
          const fromId = arrow.startBinding?.elementId;
          const toId = arrow.endBinding?.elementId;
          if (fromId && toId && nodeLabelMap.has(fromId) && nodeLabelMap.has(toId)) {
            connections.push(`${nodeLabelMap.get(fromId)} -> ${nodeLabelMap.get(toId)}`);
          }
        });

        let summary = `Whiteboard Topology (${rectNodes.length} components, ${arrowNodes.length} connectors):`;
        if (connections.length > 0) {
          summary += `\nConnections: [${connections.join(', ')}]`;
        }
        const labels = Array.from(nodeLabelMap.values());
        if (labels.length > 0) {
          summary += `\nComponents: [${labels.join(', ')}]`;
        }

        onElementsChange(summary);
      }, 300);
    },
    [onElementsChange]
  );

  const handleAddStencil = useCallback(
    (stencil: any) => {
      if (!excalidrawAPI) return;

      const currentElements = excalidrawAPI.getSceneElements();
      const idx = elementCounterRef.current++;

      // Place in the visible center of the current viewport, accounting for zoom
      const appState = excalidrawAPI.getAppState();
      const zoom = appState?.zoom?.value || 1;
      const viewCenterX = -(appState?.scrollX || 0) + (appState?.width || 800) / (2 * zoom);
      const viewCenterY = -(appState?.scrollY || 0) + (appState?.height || 600) / (2 * zoom);

      const width = stencil.width || 150;
      const height = stencil.height || 75;
      const offsetX = ((idx % 5) - 2) * 28;
      const offsetY = ((idx % 4) - 1.5) * 22;
      const x = viewCenterX - width / 2 + offsetX;
      const y = viewCenterY - height / 2 + offsetY;

      const newElements = convertToExcalidrawElements([
        {
          type: 'rectangle',
          x,
          y,
          width,
          height,
          strokeColor: stencil.color || '#3b82f6',
          backgroundColor: stencil.bgColor || '#1e3a8a',
          fillStyle: 'solid',
          strokeWidth: 2,
          strokeStyle: 'solid',
          roughness: 0,
          opacity: 100,
          roundness: { type: 3 },
          label: {
            text: stencil.label || stencil.name,
            fontSize: 14,
            fontFamily: 1,
            strokeColor: '#ffffff',
            textAlign: 'center',
            verticalAlign: 'middle'
          }
        }
      ]);

      const containerEl = newElements.find((el: any) => el.type === 'rectangle') || newElements[0];

      excalidrawAPI.updateScene({
        elements: [...currentElements, ...newElements],
        appState: containerEl
          ? {
              selectedElementIds: { [containerEl.id]: true }
            }
          : undefined
      });
    },
    [excalidrawAPI]
  );

  return (
    <div className="relative w-full h-full bg-[#121212] overflow-hidden flex flex-col">
      <SystemDesignPalette onSelectStencil={handleAddStencil} />
      <div className="flex-1 w-full h-full">
        <Excalidraw
          excalidrawAPI={(api) => setExcalidrawAPI(api)}
          onChange={handleSceneChange}
          theme="dark"
          initialData={{
            appState: {
              viewBackgroundColor: "#121212",
              currentItemStrokeColor: "#3b82f6",
              currentItemBackgroundColor: "#1e3a8a",
              theme: "dark"
            }
          }}
          UIOptions={{
            canvasActions: {
              changeViewBackgroundColor: true,
              clearCanvas: true,
              loadScene: false,
              saveToActiveFile: false,
              toggleTheme: false
            }
          }}
        />
      </div>
    </div>
  );
};
