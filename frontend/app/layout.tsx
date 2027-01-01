import "@fontsource-variable/inter";
import "./globals.css";
import Shell from "./ui/shell";
export const metadata = { title: "FinSight AI | Financial research" };
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
