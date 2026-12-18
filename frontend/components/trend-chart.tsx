"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDay } from "@/lib/format";
import type { Dashboard } from "@/lib/types";

export function TrendChart({ data }: { data: Dashboard["trend"] }) {
  return (
    <figure>
      <figcaption className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        <span className="legend" data-series="completed">
          Completed
        </span>
        <span className="legend" data-series="other">
          Any other result
        </span>
      </figcaption>
      <div className="h-56" aria-hidden>
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 600, height: 224 }}>
          <BarChart
            data={data}
            margin={{ top: 4, right: 0, bottom: 0, left: -24 }}
            maxBarSize={22}
            accessibilityLayer={false}
          >
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis
              dataKey="day"
              tickFormatter={formatDay}
              tickLine={false}
              axisLine={false}
              tick={{ fill: "var(--mute)", fontSize: 13 }}
              minTickGap={24}
            />
            <YAxis
              allowDecimals={false}
              tickLine={false}
              axisLine={false}
              tick={{ fill: "var(--mute)", fontSize: 13 }}
            />
            <Tooltip
              cursor={{ fill: "var(--panel)" }}
              labelFormatter={(day) => formatDay(String(day))}
              contentStyle={{
                background: "var(--bg)",
                border: "1px solid var(--line)",
                borderRadius: 6,
                color: "var(--ink)",
              }}
              itemStyle={{ color: "var(--ink)" }}
            />
            <Bar
              dataKey="completed"
              name="Completed"
              stackId="a"
              fill="var(--series-1)"
              stroke="var(--bg)"
              isAnimationActive={false}
            />
            <Bar
              dataKey="other"
              name="Any other result"
              stackId="a"
              fill="var(--series-2)"
              stroke="var(--bg)"
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer py-1 text-mute">Show as table</summary>
        <table className="mt-2">
          <thead>
            <tr>
              <th scope="col">Day</th>
              <th scope="col">Completed</th>
              <th scope="col">Any other result</th>
            </tr>
          </thead>
          <tbody>
            {data.map((point) => (
              <tr key={point.day}>
                <td>{formatDay(point.day)}</td>
                <td>{point.completed}</td>
                <td>{point.other}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
