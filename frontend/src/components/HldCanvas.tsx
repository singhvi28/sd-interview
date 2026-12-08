import React, { useState, useRef, useCallback } from 'react';
import { Excalidraw } from '@excalidraw/excalidraw';
import { SystemDesignPalette } from './SystemDesignPalette';

interface HldCanvasProps {
  onElementsChange?: (summary: string) => void;
}

export const HldCanvas: React.FC<HldCanvasProps> = ({ onElementsChange }) => {
  const [excalidrawAPI, setExcalidrawAPI] = useState<any>(null);
  const elementCounterRef = useRef(1);

  // Summarize canvas elements for the AI interviewer context
  const handleSceneChange = useCallback(
    (elements: readonly any[]) => {
      if (!onElementsChange) return;

      const active = elements.filter((el) => !el.isDeleted);
      if (active.length === 0) {
        onElementsChange('Whiteboard is currently empty.');
        return;
      }

      const textNodes = active.filter((el) => el.type === 'text').map((el) => el.text.replace('\n', ' '));
      const rectNodes = active.filter((el) => el.type === 'rectangle');
      const arrowNodes = active.filter((el) => el.type === 'arrow');

      let summary = `Whiteboard has ${active.length} elements (${rectNodes.length} architecture nodes, ${arrowNodes.length} connectors).`;
      if (textNodes.length > 0) {
        summary += ` Labels: [${textNodes.join(', ')}]`;
      }
      onElementsChange(summary);
    },
    [onElementsChange]
  );

  const handleAddStencil = useCallback(
    (stencil: any) => {
      if (!excalidrawAPI) return;

      const currentElements = excalidrawAPI.getSceneElements();
      const idBase = `sd_${Date.now()}_${elementCounterRef.current++}`;

      // Place in center view area
      const appState = excalidrawAPI.getAppState();
      const viewCenterX = -appState.scrollX + appState.width / 2;
      const viewCenterY = -appState.scrollY + appState.height / 2;

      const x = viewCenterX - (stencil.width || 140) / 2 + ((elementCounterRef.current * 20) % 100);
      const y = viewCenterY - (stencil.height || 70) / 2 + ((elementCounterRef.current * 15) % 80);

      // 1. Container box
      const rectElement = {
        id: `${idBase}_box`,
        type: 'rectangle',
        x,
        y,
        width: stencil.width || 140,
        height: stencil.height || 70,
        angle: 0,
        strokeColor: stencil.color || '#3b82f6',
        backgroundColor: stencil.bgColor || '#1e3a8a',
        fillStyle: 'solid',
        strokeWidth: 2,
        strokeStyle: 'solid',
        roughness: 0,
        opacity: 100,
        groupIds: [idBase],
        roundness: { type: 3 },
        isDeleted: false
      };

      // 2. Centered label text
      const textElement = {
        id: `${idBase}_text`,
        type: 'text',
        x: x + 10,
        y: y + 16,
        width: (stencil.width || 140) - 20,
        height: 35,
        angle: 0,
        strokeColor: '#ffffff',
        backgroundColor: 'transparent',
        fillStyle: 'solid',
        strokeWidth: 1,
        strokeStyle: 'solid',
        roughness: 0,
        opacity: 100,
        groupIds: [idBase],
        isDeleted: false,
        text: stencil.label || stencil.name,
        fontSize: 14,
        fontFamily: 1,
        textAlign: 'center',
        verticalAlign: 'middle',
        containerId: `${idBase}_box`,
        originalText: stencil.label || stencil.name
      };

      excalidrawAPI.updateScene({
        elements: [...currentElements, rectElement, textElement]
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
