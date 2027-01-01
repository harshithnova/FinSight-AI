import { Heading } from "../ui/shared";
import { HistoryList } from "../ui/history";
export default function Page() {
  return (
    <>
      <Heading
        title="Research History"
        subtitle="Review recorded findings, sources and execution details without rerunning research."
      />
      <HistoryList />
    </>
  );
}
