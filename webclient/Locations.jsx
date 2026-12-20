import React from "react";
import areas from "./areas.json";
function locate(site, [name, latitude, longitude]) {
  return { ...site, name, latitude, longitude };
}
export function defaults(d) {
  return {
    kitchen: locate(d.kitchen, areas[0]),
    shelters: d.shelters.map((s, i) => locate(s, areas[i + 1])),
  };
}
