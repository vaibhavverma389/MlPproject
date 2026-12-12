import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "@/hooks/useTheme";
import { AuthProvider } from "@/hooks/useAuth";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage } from "@/pages/LoginPage";
import { ScoreDisclaimerBanner } from "@/components/common/ScoreDisclaimerBanner";
import { ModelPerformancePage } from "@/pages/ModelPerformancePage";
import { analyticsApi } from "@/services/api";

function renderWithProviders(ui: React.ReactElement) {
  return render(
    <ThemeProvider>
      <AuthProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

describe("HireMatch AI Frontend Components", () => {
  it("renders landing page with semantic similarity distinction", () => {
    renderWithProviders(<LandingPage />);
    expect(screen.getByText(/Semantic Resume & Job Matching/i)).toBeInTheDocument();
    expect(screen.getByText(/Semantic Similarity ≠ Hiring Probability/i)).toBeInTheDocument();
  });

  it("validates login form with Zod before submitting", async () => {
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() => {
      expect(screen.getByText(/Enter a valid email address/i)).toBeInTheDocument();
    });
  });

  it("renders explicit similarity disclaimer banner", () => {
    render(<ScoreDisclaimerBanner />);
    expect(screen.getByText(/NOT a hiring probability/i)).toBeInTheDocument();
  });

  it("renders genuine model performance metrics and honest pending training state", async () => {
    vi.spyOn(analyticsApi, "trainingMetrics").mockResolvedValueOnce({
      training_architecture_note: "Model training is executed offline in Google Colab GPU.",
      live_model: {
        ready: true,
        model_stage: "pretrained_baseline",
        model_version: "baseline:sentence-transformers/all-MiniLM-L6-v2",
        device: "cpu",
        max_seq_length: 256,
        embedding_dimension: 384,
        cache: { size: 2, max_size: 2048, hits: 1, misses: 2 },
      },
      evaluation_summary: {
        dataset_version: "1.0.0-grouped-resume-split",
        finetuned_status: "pending_training",
        models: [
          {
            model: "TF-IDF + Cosine Baseline",
            num_test_pairs: 941,
            mse: 0.243,
            rmse: 0.493,
            rmse_100_scale: 49.29,
            mae: 0.425,
            spearman: 0.1372,
            pearson: 0.1354,
            precision_at_5: 0.42,
            recall_at_10: 0.6967,
            ndcg_at_10: 0.6421,
            valid_ranking_groups: 30,
            total_latency_ms: 1850,
            latency_ms_per_pair: 1.97,
          },
        ],
        observations: ["Zero-shot MiniLM outperforms TF-IDF."],
        limitations: ["Weak labels from 3-tier ATS bands."],
      },
      dataset_metadata: null,
      error_analysis: null,
      training_runs: [],
    });

    renderWithProviders(<ModelPerformancePage />);
    await waitFor(() => {
      expect(screen.getByText("TF-IDF + Cosine Baseline")).toBeInTheDocument();
      expect(screen.getByText(/No completed GPU fine-tuning runs recorded yet/i)).toBeInTheDocument();
    });
  });
});
