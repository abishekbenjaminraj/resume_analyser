import { ChangeEvent, FormEvent, useMemo, useState } from "react";

import { API_BASE_URL } from "./config";

type UploadResponse = {
  resume_id: string;
  filename: string;
  message: string;
};

type AnalysisResponse = {
  score: number | null;
  strengths: string[];
  weaknesses: string[];
  suggestions: string[];
  missing_skills: string[];
  summary: string;
};

type StatusTone = "neutral" | "success" | "error";

type ApiError = {
  detail?: string;
};

const emptyAnalysis: AnalysisResponse = {
  score: null,
  strengths: [],
  weaknesses: [],
  suggestions: [],
  missing_skills: [],
  summary: "Upload and analyze a resume to see structured feedback.",
};

function App() {
  const [file, setFile] = useState<File | null>(null);
  const [resumeId, setResumeId] = useState<string>("");
  const [uploadMessage, setUploadMessage] = useState<string>("");
  const [uploadTone, setUploadTone] = useState<StatusTone>("neutral");
  const [analysisStatus, setAnalysisStatus] = useState<string>("Waiting");
  const [analysis, setAnalysis] = useState<AnalysisResponse>(emptyAnalysis);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);

  const canAnalyze = useMemo(() => Boolean(resumeId) && !isAnalyzing, [resumeId, isAnalyzing]);

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const selectedFile = event.target.files?.[0] ?? null;
    setFile(selectedFile);
  };

  const handleUpload = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!file) {
      setUploadTone("error");
      setUploadMessage("Please choose a resume file first.");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    setIsUploading(true);
    setUploadTone("neutral");
    setUploadMessage("Uploading resume...");

    try {
      const response = await fetch(`${API_BASE_URL}/upload`, {
        method: "POST",
        body: formData,
      });

      const data = (await response.json()) as UploadResponse | ApiError;
      if (!response.ok) {
        throw new Error("detail" in data ? data.detail || "Failed to upload resume." : "Failed to upload resume.");
      }

      if (!("resume_id" in data)) {
        throw new Error("Upload response format is invalid.");
      }

      setResumeId(data.resume_id);
      setUploadTone("success");
      setUploadMessage(data.message || "Resume uploaded successfully.");
      setAnalysisStatus("Ready");
      setAnalysis(emptyAnalysis);
    } catch (error) {
      setResumeId("");
      setUploadTone("error");
      setUploadMessage(error instanceof Error ? error.message : "Unexpected upload error.");
    } finally {
      setIsUploading(false);
    }
  };

  const handleAnalyze = async () => {
    if (!resumeId) {
      setUploadTone("error");
      setUploadMessage("Upload a resume before analysis.");
      return;
    }

    setIsAnalyzing(true);
    setAnalysisStatus("Analyzing");
    setAnalysis((current) => ({
      ...current,
      summary: "Running AI analysis. This may take a few seconds.",
    }));

    try {
      const response = await fetch(`${API_BASE_URL}/analyze`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ resume_id: resumeId }),
      });

      const data = (await response.json()) as AnalysisResponse | ApiError;
      if (!response.ok) {
        throw new Error("detail" in data ? data.detail || "Failed to analyze resume." : "Failed to analyze resume.");
      }

      if (!("score" in data)) {
        throw new Error("Analysis response format is invalid.");
      }

      setAnalysis(data);
      setAnalysisStatus("Complete");
    } catch (error) {
      setAnalysis({
        ...emptyAnalysis,
        summary: error instanceof Error ? error.message : "Unexpected analysis error.",
      });
      setAnalysisStatus("Error");
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <div className="page-shell">
      <header className="hero">
        <div>
          <p className="eyebrow">AI-Powered Resume Review</p>
          <h1>Resume Analyzer</h1>
          <p className="hero-copy">
            Upload your resume, run an AI review, and get structured suggestions to improve impact,
            readability, and ATS performance.
          </p>
        </div>

        <div className="hero-card">
          <div className="hero-stat">
            <span>Review Areas</span>
            <strong>Skills | Experience | Projects | ATS</strong>
          </div>
          <div className="hero-stat">
            <span>Output</span>
            <strong>Score, strengths, weaknesses, suggestions</strong>
          </div>
        </div>
      </header>

      <main className="grid">
        <section className="panel">
          <div className="panel-header">
            <h2>Upload Resume</h2>
            <span className="badge">PDF / DOCX / TXT</span>
          </div>

          <form className="stack" onSubmit={handleUpload}>
            <label className="upload-box" htmlFor="resume-file">
              <input id="resume-file" type="file" accept=".pdf,.docx,.txt" onChange={handleFileChange} required />
              <span className="upload-title">{file ? file.name : "Choose a resume file"}</span>
              <span className="upload-subtitle">Drag and drop or browse from your device</span>
            </label>
            <button className="btn btn-primary" type="submit" disabled={isUploading}>
              {isUploading ? "Uploading..." : "Upload Resume"}
            </button>
          </form>

          {uploadMessage ? <div className={`message ${uploadTone === "error" ? "error" : uploadTone === "success" ? "success" : ""}`}>{uploadMessage}</div> : null}

          <div className="resume-meta">
            <div>
              <span className="meta-label">Resume ID</span>
              <code>{resumeId || "Not uploaded yet"}</code>
            </div>

            <button className="btn btn-secondary" type="button" onClick={handleAnalyze} disabled={!canAnalyze}>
              {isAnalyzing ? "Analyzing..." : "Analyze Resume"}
            </button>
          </div>
        </section>

        <section className="panel">
          <div className="panel-header">
            <h2>Analysis Result</h2>
            <span className="status-pill">{analysisStatus}</span>
          </div>

          <div className="score-card">
            <span>Overall Score</span>
            <strong>{analysis.score ?? "--"}</strong>
            <p>{analysis.summary}</p>
          </div>

          <div className="result-grid">
            <ResultCard title="Strengths" items={analysis.strengths} emptyMessage="No strengths returned." />
            <ResultCard title="Weaknesses" items={analysis.weaknesses} emptyMessage="No weaknesses returned." />
            <ResultCard title="Suggestions" items={analysis.suggestions} emptyMessage="No suggestions returned." />
            <ResultCard title="Missing Skills" items={analysis.missing_skills} emptyMessage="No missing skills returned." />
          </div>
        </section>
      </main>
    </div>
  );
}

type ResultCardProps = {
  title: string;
  items: string[];
  emptyMessage: string;
};

function ResultCard({ title, items, emptyMessage }: ResultCardProps) {
  const content = items.length ? items : [emptyMessage];

  return (
    <div className="result-card">
      <h3>{title}</h3>
      <ul className="result-list">
        {content.map((item) => (
          <li key={`${title}-${item}`}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

export default App;
