import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import { ShieldCheck, Scan, Brain, FileCheck, ArrowRight, Moon, Sun } from "lucide-react";
import { Button } from "@/shared/ui/button";
import { APP_NAME } from "@/lib/constants";
import { useTheme } from "@/lib/theme-provider";
import { isAuthenticated } from "@/lib/auth-storage";

const features = [
  {
    icon: Scan,
    title: "OCR Document Scanning",
    description: "Extract text and fields from ID documents with high accuracy using advanced OCR technology.",
  },
  {
    icon: Brain,
    title: "AI Forgery Detection",
    description: "Deep learning models detect tampering, Photoshop edits, and forgery patterns in uploaded documents.",
  },
  {
    icon: ShieldCheck,
    title: "Face Matching",
    description: "Compare selfie against ID photo with liveness detection to prevent spoofing attacks.",
  },
  {
    icon: FileCheck,
    title: "Instant Reports",
    description: "Get detailed verification reports with confidence scores, heatmaps, and actionable recommendations.",
  },
];

const steps = [
  { number: "01", title: "Upload ID & Selfie", description: "Capture or upload your government ID and a live selfie." },
  { number: "02", title: "AI Analysis", description: "Our pipeline runs OCR, forgery detection, and face matching in seconds." },
  { number: "03", title: "Get Results", description: "Review the detailed report with scores, heatmaps, and a clear verdict." },
];

const fadeUp = {
  initial: { opacity: 0, y: 20 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true },
  transition: { duration: 0.5 },
};

export default function LandingPage() {
  const { theme, toggle } = useTheme();

  if (isAuthenticated()) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="text-center">
          <h1 className="text-2xl font-bold">You're signed in</h1>
          <p className="mt-2 text-muted-foreground">Go to your dashboard to start verifying.</p>
          <Link to="/dashboard">
            <Button className="mt-4">Go to Dashboard</Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="sticky top-0 z-50 border-b bg-background/80 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Link to="/" className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary">
              <ShieldCheck className="h-4 w-4 text-primary-foreground" />
            </div>
            <span className="text-sm font-semibold">{APP_NAME}</span>
          </Link>
          <nav className="flex items-center gap-4">
            <button onClick={toggle} className="rounded-lg p-2 text-muted-foreground hover:bg-accent">
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <Link to="/login">
              <Button variant="ghost" size="sm">Sign in</Button>
            </Link>
            <Link to="/register">
              <Button size="sm">Get Started</Button>
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden border-b">
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-primary/5 via-transparent to-transparent" />
        <div className="mx-auto max-w-6xl px-6 py-24 md:py-32">
          <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }} className="mx-auto max-w-3xl text-center">
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border bg-muted px-4 py-1.5 text-xs font-medium text-muted-foreground">
              <ShieldCheck className="h-3 w-3 text-primary" />
              AI-Powered Identity Verification
            </div>
            <h1 className="text-4xl font-bold tracking-tight md:text-6xl">
              Verify Identities with{" "}
              <span className="bg-gradient-to-r from-primary to-primary/60 bg-clip-text text-transparent">AI Precision</span>
            </h1>
            <p className="mt-6 text-lg text-muted-foreground md:text-xl">
              Upload an ID document and selfie. Our AI pipeline runs OCR, forgery detection, and face matching to deliver a comprehensive verification report in seconds.
            </p>
            <div className="mt-8 flex items-center justify-center gap-4">
              <Link to="/register">
                <Button size="lg" className="gap-2">
                  Start Free Trial <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/login">
                <Button variant="outline" size="lg">Sign In</Button>
              </Link>
            </div>
          </motion.div>

          {/* Dashboard preview */}
          <motion.div
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.3 }}
            className="mx-auto mt-16 max-w-4xl"
          >
            <div className="overflow-hidden rounded-xl border bg-card shadow-2xl">
              <div className="flex items-center gap-2 border-b bg-muted/50 px-4 py-3">
                <div className="h-3 w-3 rounded-full bg-destructive" />
                <div className="h-3 w-3 rounded-full bg-warning" />
                <div className="h-3 w-3 rounded-full bg-success" />
                <div className="ml-4 text-xs text-muted-foreground">VerifID Dashboard</div>
              </div>
              <div className="grid grid-cols-3 gap-4 p-6">
                {[
                  { label: "Verifications", value: "1,247", change: "+12%" },
                  { label: "Accuracy", value: "98.3%", change: "+2.1%" },
                  { label: "Avg. Time", value: "2.4s", change: "-0.3s" },
                ].map((stat) => (
                  <div key={stat.label} className="rounded-lg border p-4">
                    <p className="text-sm text-muted-foreground">{stat.label}</p>
                    <p className="mt-1 text-2xl font-bold">{stat.value}</p>
                    <p className="text-xs text-success">{stat.change}</p>
                  </div>
                ))}
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Features */}
      <section className="border-b py-24">
        <div className="mx-auto max-w-6xl px-6">
          <motion.div {...fadeUp} className="text-center">
            <h2 className="text-3xl font-bold">Everything you need for ID verification</h2>
            <p className="mt-4 text-muted-foreground">Three powerful AI models work together to verify authenticity.</p>
          </motion.div>
          <div className="mt-16 grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            {features.map((feature, i) => (
              <motion.div
                key={feature.title}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.5, delay: i * 0.1 }}
                className="group rounded-xl border bg-card p-6 transition-all hover:shadow-md hover:-translate-y-0.5"
              >
                <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <feature.icon className="h-5 w-5" />
                </div>
                <h3 className="font-semibold">{feature.title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{feature.description}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section className="border-b py-24">
        <div className="mx-auto max-w-6xl px-6">
          <motion.div {...fadeUp} className="text-center">
            <h2 className="text-3xl font-bold">How it works</h2>
            <p className="mt-4 text-muted-foreground">Three simple steps to verify any identity document.</p>
          </motion.div>
          <div className="mt-16 grid gap-8 md:grid-cols-3">
            {steps.map((step, i) => (
              <motion.div
                key={step.number}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.5, delay: i * 0.15 }}
                className="relative text-center"
              >
                <div className="mx-auto mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10 text-2xl font-bold text-primary">
                  {step.number}
                </div>
                <h3 className="text-lg font-semibold">{step.title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{step.description}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-24">
        <div className="mx-auto max-w-4xl px-6 text-center">
          <motion.div {...fadeUp}>
            <h2 className="text-3xl font-bold">Ready to get started?</h2>
            <p className="mt-4 text-lg text-muted-foreground">
              Sign up free and start verifying identities in minutes.
            </p>
            <div className="mt-8 flex items-center justify-center gap-4">
              <Link to="/register">
                <Button size="lg" className="gap-2">
                  Create Free Account <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/login">
                <Button variant="outline" size="lg">Sign In</Button>
              </Link>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t py-8">
        <div className="mx-auto max-w-6xl px-6 text-center text-sm text-muted-foreground">
          <p>&copy; {new Date().getFullYear()} {APP_NAME}. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
