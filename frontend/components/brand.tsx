import { Layers3 } from "lucide-react";
export function Logo() {
  return (
    <div className="logo row">
      <b>
        <Layers3 />
      </b>
      <strong>
        Nexus<span>AI</span>
      </strong>
    </div>
  );
}
export function Art() {
  return (
    <svg viewBox="0 0 500 310" className="art" aria-hidden="true">
      <defs>
        <pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse">
          <circle cx="1" cy="1" r=".9" fill="#9194cb" opacity=".5" />
        </pattern>
      </defs>
      <rect width="500" height="310" fill="url(#dots)" />
      {[0, 1, 2].map((i) => (
        <g
          key={i}
          transform={
            "translate(250 " + (203 - i * 48) + ") scale(1 .485) rotate(45)"
          }
        >
          <rect
            x="-123"
            y="-123"
            width="246"
            height="246"
            rx="23"
            fill={["#30316a", "#5154be", "#e4e6ff"][i]}
            stroke="#acaeff"
            strokeWidth="2"
          />
          {Array.from({ length: 6 }, (_, j) => (
            <path
              key={j}
              d={
                "M-81 " +
                (-70 + 27 * j) +
                " h" +
                (j === 0 ? 76 : j === 5 ? 110 : 161)
              }
              stroke={i === 2 ? "#7378dd" : "#bbbfff"}
              strokeWidth={j ? 6 : 15}
              strokeLinecap="round"
            />
          ))}
        </g>
      ))}
    </svg>
  );
}
