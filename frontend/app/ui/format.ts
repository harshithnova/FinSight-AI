// Keep the API's decimal strings intact except redundant monetary zeros.
export function amount(s: string, money = true) {
  const [whole, frac] = s.split(".");
  return (
    (whole === "-0" ? "-0" : BigInt(whole).toLocaleString("en-IN")) +
    (frac && (!money || /[1-9]/.test(frac)) ? "." + frac : "")
  );
}
export function duration(ms: number) {
  return ms >= 1000 ? (ms / 1000).toFixed(2) + " s" : ms + " ms";
}
export const issuers = {
  INFY: "Infosys",
  TCS: "Tata Consultancy Services",
} as const;
export type Code = keyof typeof issuers;
export const codes = Object.keys(issuers) as Code[];
export const pair: [Code, Code] = [codes[0], codes[1]];
export const isCode = (s: string): s is Code => Object.hasOwn(issuers, s);
