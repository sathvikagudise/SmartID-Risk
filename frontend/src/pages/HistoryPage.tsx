import { useState, useMemo } from "react";
import { motion } from "framer-motion";
import { Search, CheckCircle2, XCircle, ChevronLeft, ChevronRight, Clock } from "lucide-react";
import { Card, CardContent } from "@/shared/ui/card";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Skeleton } from "@/shared/ui/skeleton";
import { useHistory } from "@/features/verification/hooks";

const container = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.05 },
  },
};

const item = {
  hidden: { opacity: 0, y: 10 },
  show: { opacity: 1, y: 0 },
};

export default function HistoryPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "verified" | "rejected">("all");
  const { data, isLoading } = useHistory(page);

  const filtered = useMemo(() => {
    if (!data) return [];
    let items = data.items;
    if (search) {
      const q = search.toLowerCase();
      items = items.filter(
        (i) =>
          String(i.request_id).toLowerCase().includes(q) ||
          new Date(i.created_at).toLocaleDateString().toLowerCase().includes(q),
      );
    }
    if (statusFilter !== "all") {
      items = items.filter((i) => i.status === statusFilter);
    }
    return items;
  }, [data, search, statusFilter]);

  const totalPages = data ? Math.ceil(data.total / data.per_page) : 0;

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      <motion.div variants={item}>
        <h1 className="text-2xl font-bold tracking-tight">Verification History</h1>
        <p className="mt-1 text-muted-foreground">
          {data ? `${data.total} total verification${data.total !== 1 ? "s" : ""}` : "Loading..."}
        </p>
      </motion.div>

      {/* Filters */}
      <motion.div variants={item} className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Search by ID or date..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <div className="flex gap-1">
          {(["all", "verified", "rejected"] as const).map((s) => (
            <Button
              key={s}
              variant={statusFilter === s ? "default" : "outline"}
              size="sm"
              onClick={() => setStatusFilter(s)}
              className="capitalize"
            >
              {s === "verified" && <CheckCircle2 className="mr-1.5 h-3.5 w-3.5" />}
              {s === "rejected" && <XCircle className="mr-1.5 h-3.5 w-3.5" />}
              {s}
            </Button>
          ))}
        </div>
      </motion.div>

      {/* Content */}
      <motion.div variants={item}>
        <Card>
          <CardContent className="p-0">
            {isLoading ? (
              <div className="space-y-1 p-6">
                {Array.from({ length: 5 }).map((_, i) => (
                  <Skeleton key={i} className="h-14 w-full" />
                ))}
              </div>
            ) : filtered.length === 0 ? (
              <div className="flex flex-col items-center py-12 text-center">
                <div className="rounded-full bg-muted p-3">
                  <Clock className="h-6 w-6 text-muted-foreground" />
                </div>
                <h3 className="mt-4 font-medium">No verifications found</h3>
                <p className="mt-1 text-sm text-muted-foreground">
                  {search || statusFilter !== "all" ? "Try adjusting your filters." : "Complete your first verification to see it here."}
                </p>
              </div>
            ) : (
              <div className="divide-y">
                {filtered.map((h) => (
                  <motion.div
                    key={h.id}
                    variants={item}
                    className="flex items-center justify-between px-6 py-4 transition-colors hover:bg-muted/50"
                  >
                    <div className="flex items-center gap-4">
                      <Badge variant={h.status === "verified" ? "default" : "destructive"}>
                        {h.status === "verified" ? (
                          <CheckCircle2 className="mr-1 h-3 w-3" />
                        ) : (
                          <XCircle className="mr-1 h-3 w-3" />
                        )}
                        {h.status}
                      </Badge>
                      <div>
                        <p className="font-mono text-xs text-muted-foreground">
                          {String(h.request_id).slice(0, 12)}...
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {new Date(h.created_at).toLocaleDateString(undefined, {
                            year: "numeric",
                            month: "short",
                            day: "numeric",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </p>
                      </div>
                    </div>
                    <span className={`text-sm font-bold ${h.status === "verified" ? "text-green-500" : "text-red-500"}`}>
                      {(h.score * 100).toFixed(1)}%
                    </span>
                  </motion.div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </motion.div>

      {/* Pagination */}
      {totalPages > 1 && (
        <motion.div variants={item} className="flex items-center justify-between">
          <p className="text-sm text-muted-foreground">
            Page {page} of {totalPages}
          </p>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)} className="gap-1">
              <ChevronLeft className="h-4 w-4" /> Previous
            </Button>
            <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage(page + 1)} className="gap-1">
              Next <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </motion.div>
      )}
    </motion.div>
  );
}
