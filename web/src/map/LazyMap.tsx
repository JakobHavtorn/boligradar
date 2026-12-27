import { Component, lazy, Suspense, type ReactNode } from "react";

import type { CanvasProps } from "./MapCanvas";

const MapCanvas = lazy(() => import("./MapCanvas"));

/** The map, or a message in its place when this browser cannot draw it. The rest of the page still works. */
export const LazyMap = (props: CanvasProps) => (
  <IfItFails message="This browser cannot show the map. The list has all homes.">
    <Suspense fallback={<div className="map-canvas" />}>
      <MapCanvas {...props} />
    </Suspense>
  </IfItFails>
);

class IfItFails extends Component<{ message: string; children: ReactNode }, { hasFailed: boolean }> {
  override state = { hasFailed: false };

  static getDerivedStateFromError() {
    return { hasFailed: true };
  }

  override render() {
    if (!this.state.hasFailed) return this.props.children;
    return (
      <div className="map-canvas map-failed">
        <p role="alert">{this.props.message}</p>
      </div>
    );
  }
}
