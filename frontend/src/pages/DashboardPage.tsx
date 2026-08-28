import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import { ShieldCheck, Clock, TrendingUp, Activity, ArrowRight, CheckCircle2, XCircle } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/shared/ui/card";
import { Button } from "@/shared/ui/button";
import { Badge } from "@/shared/ui/badge";
import { Skeleton } from "@/shared/ui/skeleton";
import { useMe } from "@/features/auth/hooks";
import { useHistory } from "@/features/verification/hooks";

const container = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.1 },
  },
};

const item = {
  hidden: { opacity: 0, y: 20 },
  show: { opacity: 1, y: 0 },
};

export default function DashboardPage() {
  const { data: user } = useMe();
  const { data: history, isLoading } = useHistory(1);

  const stats = [
    {
      label: "Total Verifications",
      value: history?.total ?? 0,
      icon: Activity,
      color: "text-blue-500",
      bg: "bg-blue-500/10",
    },
    {
      label: "Verified",
      value: history?.items?.filter((i) => i.status === "verified").length ?? 0,
      icon: CheckCircle2,
      color: "text-green-500",
      bg: "bg-green-500/10",
    },
    {
      label: "Rejected",
      value: history?.items?.filter((i) => i.status === "rejected").length ?? 0,
      icon: XCircle,
      color: "text-red-500",
      bg: "bg-red-500/10",
    },
    {
      label: "Avg. Score",
      value: history?.items?.length
        ? `${((history.items.reduce((a, i) => a + i.score, 0) / history.items.length) * 100).toFixed(1)}%`
        : "-",
      icon: TrendingUp,
      color: "text-purple-500",
      bg: "bg-purple-500/10",
    },
  ];

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-8">
      {/* Welcome */}
      <motion.div variants={item}>
        <h1 className="text-2xl font-bold tracking-tight">
          Welcome back, {user?.username || "User"}
        </h1>
        <p className="mt-1 text-muted-foreground">
          Here's your verification overview.
        </p>
      </motion.div>

      {/* Stats grid */}
      <motion.div variants={item} className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat) => (
          <Card key={stat.label} className="transition-all hover:shadow-md">
            <CardContent className="p-6">
              <div className="flex items-center justify-between">
                <div className={`rounded-lg p-2 ${stat.bg}`}>
                  <stat.icon className={`h-5 w-5 ${stat.color}`} />
                </div>
              </div>
              <p className="mt-4 text-2xl font-bold">
                {isLoading ? <Skeleton className="h-7 w-16" /> : stat.value}
              </p>
              <p className="text-sm text-muted-foreground">{stat.label}</p>
            </CardContent>
          </Card>
        ))}
      </motion.div>

      {/* Quick actions */}
      <motion.div variants={item} className="grid gap-6 md:grid-cols-2">
        <Card className="transition-all hover:shadow-md">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-primary" />
              New Verification
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">
              Upload an ID document and selfie to run a full verification check.
            </p>
            <Link to="/verify">
              <Button className="mt-4 gap-2">
                Start Verification <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </CardContent>
        </Card>

        <Card className="transition-all hover:shadow-md">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Clock className="h-4 w-4 text-primary" />
              Recent Activity
            </CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="space-y-3">
                {Array.from({ length: 3 }).map((_, i) => (
                  <Skeleton key={i} className="h-8 w-full" />
                ))}
              </div>
            ) : history && history.items.length > 0 ? (
              <div className="space-y-3">
                {history.items.slice(0, 3).map((h) => (
                  <div key={h.id} className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Badge variant={h.status === "verified" ? "default" : "destructive"} className="h-2 w-2 rounded-full p-0" />
                      <span className="text-sm text-muted-foreground">
                        {new Date(h.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <span className="text-sm font-medium">
                      {(h.score * 100).toFixed(1)}%
                    </span>
                  </div>
                ))}
                <Link to="/history" className="block text-center text-sm text-primary hover:underline">
                  View all history
                </Link>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">No verifications yet.</p>
            )}
          </CardContent>
        </Card>
      </motion.div>

      {/* Recent verifications table */}
      {history && history.items.length > 0 && (
        <motion.div variants={item}>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Recent Verifications</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="divide-y">
                {history.items.slice(0, 5).map((h) => (
                  <div key={h.id} className="flex items-center justify-between py-3">
                    <div className="flex items-center gap-3">
                      <Badge variant={h.status === "verified" ? "default" : "destructive"}>
                        {h.status}
                      </Badge>
                      <span className="text-sm text-muted-foreground">
                        {new Date(h.created_at).toLocaleString()}
                      </span>
                    </div>
                    <span className="text-sm font-medium">
                      {(h.score * 100).toFixed(1)}%
                    </span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </motion.div>
      )}
    </motion.div>
  );
}
