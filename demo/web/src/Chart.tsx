import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent, PointerEvent } from "react";
import type { CurvePoint, SideName, Snapshot } from "./api";
import { euros, shortEuros, SIDE_NAMES } from "./copy";

const HEIGHT = 230;
const MARGIN = { top: 22, right: 14, bottom: 24, left: 52 };
const SIDES: SideName[] = ["unmonitored", "monitored"];

/** Round step that splits `max` into two to five parts. */
function step(max: number): number {
  const base = 10 ** Math.floor(Math.log10(max));
  return [0.2, 0.5, 1, 2].map((m) => m * base).find((s) => max / s <= 5)!;
}

function ticks(max: number): number[] {
  const size = step(max);
  return Array.from({ length: Math.floor(max / size) + 1 }, (_, i) => i * size);
}

/** Spans of invoices during which the reference was in charge. */
function takeovers(s: Snapshot): [number, number][] {
  const spans: [number, number][] = [];
  let start: number | null = null;
  for (const { index, kind } of s.events) {
    if (kind === "rebuilt" && start !== null) {
      spans.push([start, index + 1]);
      start = null;
    } else if (["audit", "document", "guard", "fields"].includes(kind)) start = index;
  }
  if (start !== null) spans.push([start, s.position]);
  return spans;
}

export function Chart({ snapshot }: { snapshot: Snapshot }) {
  const { curve, position, changes, sides } = snapshot;
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const [active, setActive] = useState<number | null>(null);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry!.contentRect.width));
    observer.observe(box.current!);
    return () => observer.disconnect();
  }, []);

  const right = width - MARGIN.right;
  const bottom = HEIGHT - MARGIN.bottom;
  const maxX = Math.max(position, 1000);
  const maxY = Math.max(...SIDES.map((n) => sides[n].wrongly_paid * 1.05), 100_000);
  const x = (count: number) => MARGIN.left + (count / maxX) * (right - MARGIN.left);
  const y = (value: number) => bottom - (value / maxY) * (bottom - MARGIN.top);
  const path = (name: SideName) =>
    curve.map((p, i) => `${i ? "L" : "M"}${x(p.count).toFixed(1)},${y(p[name]).toFixed(1)}`).join("");

  const last = curve.length - 1;
  const shown = active === null ? undefined : curve[Math.min(active, last)];
  const nearest = (count: number) =>
    curve.reduce((best, p, i) => (Math.abs(p.count - count) < Math.abs(curve[best]!.count - count) ? i : best), 0);

  const onPointerMove = (event: PointerEvent<SVGSVGElement>) => {
    const offset = event.clientX - event.currentTarget.getBoundingClientRect().left - MARGIN.left;
    setActive(nearest((offset / (right - MARGIN.left)) * maxX));
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const move = { ArrowLeft: -5, ArrowRight: 5 }[event.key];
    if (!move) return;
    event.preventDefault();
    setActive((i) => Math.max(0, Math.min(last, (i ?? last) + move)));
  };

  return (
    <section className="chart" aria-labelledby="chart-title">
      <h2 id="chart-title">Euros paid against the rule, running total</h2>
      <ul className="legend">
        {SIDES.map((name) => (
          <li key={name} className={`key-${name}`}>
            {SIDE_NAMES[name]}
          </li>
        ))}
        <li className="key-reference">Reference in charge</li>
      </ul>
      <div ref={box} className="plot">
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          tabIndex={0}
          aria-label={`After ${position} invoices: ${SIDES.map((n) => `${SIDE_NAMES[n]} ${euros(sides[n].wrongly_paid)}`).join(", ")}. Use the arrow keys to read earlier values.`}
          onPointerMove={onPointerMove}
          onPointerLeave={() => setActive(null)}
          onKeyDown={onKeyDown}
          onBlur={() => setActive(null)}
        >
          {takeovers(snapshot).map(([from, to]) => (
            <rect
              key={from}
              className="takeover"
              x={x(from)}
              y={MARGIN.top}
              width={x(to) - x(from)}
              height={bottom - MARGIN.top}
            />
          ))}
          {ticks(maxY).map((value) => (
            <g key={value}>
              <line className="grid" x1={MARGIN.left} x2={right} y1={y(value)} y2={y(value)} />
              <text className="tick" x={MARGIN.left - 8} y={y(value) + 4} textAnchor="end">
                {value ? shortEuros(value) : "€0"}
              </text>
            </g>
          ))}
          {ticks(maxX)
            .filter((count) => x(count) - MARGIN.left > 60) // room for the axis title
            .map((count) => (
              <text key={count} className="tick" x={Math.min(x(count), right - 12)} y={HEIGHT - 6} textAnchor="middle">
                {count.toLocaleString("en-GB")}
              </text>
            ))}
          <text className="tick" x={MARGIN.left} y={HEIGHT - 6}>
            Invoice
          </text>
          {changes.map(({ name, index }) => (
            <g key={name}>
              <line className="change" x1={x(index)} x2={x(index)} y1={MARGIN.top - 6} y2={bottom} />
              <text className="change-label" x={x(index)} y={MARGIN.top - 10} textAnchor={x(index) > width / 2 ? "end" : "start"}>
                Rule changed
              </text>
            </g>
          ))}
          {SIDES.map((name) => (
            <path key={name} className={`line line-${name}`} d={path(name)} />
          ))}
          {shown && (
            <g>
              <line className="crosshair" x1={x(shown.count)} x2={x(shown.count)} y1={MARGIN.top} y2={bottom} />
              {SIDES.map((name) => (
                <circle key={name} className={`dot dot-${name}`} cx={x(shown.count)} cy={y(shown[name])} r={4} />
              ))}
            </g>
          )}
        </svg>
        {shown && <Tooltip point={shown} left={x(shown.count)} flip={x(shown.count) > width / 2} />}
      </div>
    </section>
  );
}

function Tooltip({ point, left, flip }: { point: CurvePoint; left: number; flip: boolean }) {
  return (
    <div className={flip ? "tooltip flip" : "tooltip"} style={{ left }} role="status">
      <p>After invoice {point.count.toLocaleString("en-GB")}</p>
      {SIDES.map((name) => (
        <p key={name} className={`key-${name}`}>
          <b>{euros(point[name])}</b> {SIDE_NAMES[name]}
        </p>
      ))}
    </div>
  );
}
