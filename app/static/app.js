(() => {
  const SAMPLE_INPUTS = {
    job_description: `Backend Engineer (AI Applications)

Responsibilities:
1. Build and maintain Python/FastAPI backend APIs.
2. Work on LLM workflows, prompt design, and result processing.
3. Improve service stability, logging, and error handling.
4. Collaborate with product, frontend, and algorithm teams.

Requirements:
1. Strong Python engineering fundamentals.
2. Experience with FastAPI, Flask, or Django.
3. Familiar with databases, HTTP APIs, and JSON processing.
4. Experience with LLM apps, RAG, Agent workflows, or prompt engineering is a plus.
5. Deployment and performance optimization experience is a plus.`,
    current_resume: `# Chen Zhang

## Education
Some University, Computer Science, Bachelor, 2021.09 - 2025.06

## Skills
Python, FastAPI, MySQL, Git

## Project Experience
### Resume Optimization Agent Backend
Built backend API services with Python and FastAPI.
Handled request validation, parsing, and API integration.

## Internship
### Backend Intern, Some Tech Company
Participated in internal backend tool development and API maintenance.`,
    experience_materials_raw: `Complete experience library:

Education:
Some University, Computer Science, Bachelor, 2021.09 - 2025.06.
GPA 3.7/4.0.
Courses: Data Structures, Databases, Operating Systems, Machine Learning, Software Engineering.

Skills:
Python, FastAPI, MySQL, Git, Linux basics, Docker basics.
Prompt engineering, RAG, vector retrieval, JSON data processing.

Project 1: Resume Optimization Agent Backend
Time: 2025.02 - 2025.04
Used FastAPI and Pydantic for backend API and schema validation.
Designed MaterialStructurer, JDAnalyzer, MatchAnalyzer, ResumeRewriter, and TruthfulnessGuard.
Implemented JSON output parsing and OpenAI-compatible integration.

Project 2: Campus Knowledge Base QA System
Time: 2024.09 - 2024.12
RAG project for campus notice and course Q&A.
Worked on data cleaning, retrieval pipeline integration, and API wrapping.

Project 3: Container Deployment Practice
Used Docker to deploy a Python web service and MySQL.
Wrote basic Dockerfile and docker-compose configuration.

Research:
Education QA System Research, 2024.03 - 2024.08.
Worked on data preprocessing, experiment comparison, and partial API implementation.

Internship:
Some Tech Company, Backend Intern, 2024.07 - 2024.09.
Participated in internal data platform API development.
Wrote Python scripts and assisted with API maintenance.`,
    target_language: "zh",
    resume_style: "balanced",
    output_format: "markdown",
  };

  const LOADING_MESSAGES = [
    "Structuring materials and reading the JD ...",
    "Matching the JD against the structured profile ...",
    "Rewriting the resume draft ...",
    "Running truthfulness checks and preparing output ...",
  ];

  const state = {
    stage: "step-6",
    submitting: false,
    lastResult: null,
    lastError: null,
    loadingTimer: null,
    loadingIndex: 0,
    meteorNodes: [],
  };

  const selectors = {
    form: "resume-form",
    button: "optimize-button",
    fillSampleButton: "fill-sample-button",
    clearFormButton: "clear-form-button",
    copyButton: "copy-resume-button",
    downloadResumeButton: "download-resume-button",
    exportJsonButton: "export-json-button",
    status: "request-status",
    error: "error-banner",
    optimizedResume: "optimized-resume-output",
    changeLog: "change-log-output",
    followUp: "follow-up-output",
    structuredProfile: "structured-profile-output",
    structuredProfileMeta: "structured-profile-meta",
    copyStructuredProfile: "copy-structured-profile-button",
    jdAnalysis: "jd-analysis-output",
    jdAnalysisMeta: "jd-analysis-meta",
    copyJdAnalysis: "copy-jd-analysis-button",
    matchAnalysis: "match-analysis-output",
    matchAnalysisMeta: "match-analysis-meta",
    copyMatchAnalysis: "copy-match-analysis-button",
  };

  const byId = (id) => document.getElementById(id);
  const formatJson = (value) => JSON.stringify(value ?? {}, null, 2);
  const getResumePdfFile = (form) => {
    const field = form.elements.namedItem("current_resume_pdf");
    return field?.files?.[0] || null;
  };
  const getMaterialsDocxFile = (form) => {
    const field = form.elements.namedItem("experience_materials_docx");
    return field?.files?.[0] || null;
  };

  const escapeHtml = (value) =>
    String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");

  const setStatus = (text, loading = false, pulsing = false) => {
    const statusNode = byId(selectors.status);
    if (!statusNode) {
      return;
    }
    statusNode.textContent = text;
    statusNode.classList.toggle("is-loading", loading);
    statusNode.classList.toggle("is-pulsing", pulsing);
  };

  const setError = (message) => {
    const errorNode = byId(selectors.error);
    if (!errorNode) {
      return;
    }
    if (!message) {
      errorNode.hidden = true;
      errorNode.textContent = "";
      return;
    }
    errorNode.hidden = false;
    errorNode.textContent = message;
  };

  const clearLoadingTicker = () => {
    if (state.loadingTimer) {
      window.clearInterval(state.loadingTimer);
      state.loadingTimer = null;
    }
  };

  const startLoadingTicker = () => {
    clearLoadingTicker();
    state.loadingIndex = 0;
    setStatus(LOADING_MESSAGES[0], true, true);
    state.loadingTimer = window.setInterval(() => {
      state.loadingIndex = (state.loadingIndex + 1) % LOADING_MESSAGES.length;
      setStatus(LOADING_MESSAGES[state.loadingIndex], true, true);
    }, 2200);
  };

  const setSubmitting = (submitting) => {
    state.submitting = submitting;

    const optimizeButton = byId(selectors.button);
    const fillButton = byId(selectors.fillSampleButton);
    const clearButton = byId(selectors.clearFormButton);

    if (optimizeButton) {
      optimizeButton.disabled = submitting;
      optimizeButton.classList.toggle("is-loading", submitting);
      optimizeButton.textContent = submitting ? "Optimizing..." : "Optimize Resume";
    }
    if (fillButton) {
      fillButton.disabled = submitting;
    }
    if (clearButton) {
      clearButton.disabled = submitting;
    }

    if (submitting) {
      startLoadingTicker();
    } else {
      clearLoadingTicker();
    }
  };

  const summarizeStructuredProfile = (profile) => {
    if (!profile || typeof profile !== "object") {
      return "No data yet";
    }
    return [
      `skills ${Array.isArray(profile.skills) ? profile.skills.length : 0}`,
      `projects ${Array.isArray(profile.project_experience) ? profile.project_experience.length : 0}`,
      `internships ${Array.isArray(profile.internship_experience) ? profile.internship_experience.length : 0}`,
      `evidence ${Array.isArray(profile.evidence_map) ? profile.evidence_map.length : 0}`,
    ].join(" · ");
  };

  const summarizeJdAnalysis = (analysis) => {
    if (!analysis || typeof analysis !== "object") {
      return "No data yet";
    }
    return [
      analysis.target_role || "unknown role",
      `keywords ${Array.isArray(analysis.keywords) ? analysis.keywords.length : 0}`,
      `required skills ${Array.isArray(analysis.required_skills) ? analysis.required_skills.length : 0}`,
    ].join(" · ");
  };

  const summarizeMatchAnalysis = (analysis) => {
    if (!analysis || typeof analysis !== "object") {
      return "No data yet";
    }
    return [
      `matched ${Array.isArray(analysis.matched_points) ? analysis.matched_points.length : 0}`,
      `addable ${Array.isArray(analysis.material_can_add) ? analysis.material_can_add.length : 0}`,
      `risks ${Array.isArray(analysis.risk_points) ? analysis.risk_points.length : 0}`,
    ].join(" · ");
  };

  const setDebugMeta = (selector, text) => {
    const node = byId(selector);
    if (node) {
      node.textContent = text;
    }
  };

  const resetDebugMeta = () => {
    setDebugMeta(selectors.structuredProfileMeta, "No data yet");
    setDebugMeta(selectors.jdAnalysisMeta, "No data yet");
    setDebugMeta(selectors.matchAnalysisMeta, "No data yet");
  };

  const renderResumePreview = (resumeText) => {
    const container = byId(selectors.optimizedResume);
    if (!container) {
      return;
    }

    if (!resumeText) {
      container.className = "resume-preview empty-state";
      container.textContent = "The optimized resume will appear here.";
      return;
    }

    const sections = [];
    let currentSection = { title: "Resume Draft", lines: [] };

    for (const rawLine of String(resumeText).split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line) {
        continue;
      }
      if (line.startsWith("## ")) {
        if (currentSection.lines.length > 0) {
          sections.push(currentSection);
        }
        currentSection = { title: line.slice(3).trim() || "Section", lines: [] };
        continue;
      }
      if (line.startsWith("# ")) {
        if (currentSection.lines.length > 0) {
          sections.push(currentSection);
        }
        currentSection = { title: line.slice(2).trim() || "Resume Draft", lines: [] };
        continue;
      }
      currentSection.lines.push(line);
    }

    if (currentSection.lines.length > 0 || sections.length === 0) {
      sections.push(currentSection);
    }

    container.className = "resume-preview";
    container.innerHTML = sections
      .map((section) => {
        const bullets = section.lines.filter((line) => line.startsWith("- "));
        const paragraphs = section.lines.filter((line) => !line.startsWith("- "));

        const paragraphHtml = paragraphs
          .map((line) => {
            const text = escapeHtml(line.replace(/^###?\s+/, ""));
            const strongClass = /[:：]/.test(line) ? " resume-line-strong" : "";
            return `<p class="resume-line${strongClass}">${text}</p>`;
          })
          .join("");

        const bulletHtml = bullets.length
          ? `<ul class="resume-bullet-list">${bullets
              .map((line) => `<li>${escapeHtml(line.slice(2).trim())}</li>`)
              .join("")}</ul>`
          : "";

        return `
          <section class="resume-block">
            <h4 class="resume-block-title">${escapeHtml(section.title)}</h4>
            ${paragraphHtml}
            ${bulletHtml}
          </section>
        `;
      })
      .join("");
  };

  const renderChangeLog = (items) => {
    const container = byId(selectors.changeLog);
    if (!container) {
      return;
    }
    if (!Array.isArray(items) || items.length === 0) {
      container.innerHTML = '<p class="empty-state">No change log items were returned.</p>';
      return;
    }
    container.innerHTML = items
      .map((item, index) => {
        const riskLevel = escapeHtml(item.risk_level ?? "unknown");
        const reason = escapeHtml(item.reason ?? "");
        const before = escapeHtml(item.before ?? "");
        const after = escapeHtml(item.after ?? "");
        const evidence = escapeHtml(item.evidence ?? "");

        return `
          <article class="change-log-item">
            <h4>Change ${index + 1}</h4>
            <div class="change-log-section">
              <span class="change-log-section-label">Before</span>
              <p>${before || "N/A"}</p>
            </div>
            <div class="change-log-section">
              <span class="change-log-section-label">After</span>
              <p>${after || "N/A"}</p>
            </div>
            <div class="change-log-section">
              <span class="change-log-section-label">Reason</span>
              <p>${reason || "N/A"}</p>
            </div>
            <div class="change-log-section">
              <span class="change-log-section-label">Evidence</span>
              <p>${evidence || "N/A"}</p>
            </div>
            <div class="change-log-meta">
              <span class="pill pill-risk-${riskLevel.toLowerCase()}">risk: ${riskLevel}</span>
            </div>
          </article>
        `;
      })
      .join("");
  };

  const renderFollowUps = (items) => {
    const container = byId(selectors.followUp);
    if (!container) {
      return;
    }
    if (!Array.isArray(items) || items.length === 0) {
      container.innerHTML = '<p class="empty-state">No follow-up questions were returned.</p>';
      return;
    }
    container.innerHTML = items
      .map(
        (item, index) => `
          <article class="follow-up-item">
            <p><strong>Q${index + 1}.</strong> ${escapeHtml(item)}</p>
          </article>
        `,
      )
      .join("");
  };

  const renderResult = (payload) => {
    renderResumePreview(payload.optimized_resume);
    renderChangeLog(payload.change_log);
    renderFollowUps(payload.follow_up_questions);

    byId(selectors.structuredProfile).textContent = formatJson(payload.structured_profile);
    byId(selectors.jdAnalysis).textContent = formatJson(payload.jd_analysis);
    byId(selectors.matchAnalysis).textContent = formatJson(payload.match_analysis);

    setDebugMeta(selectors.structuredProfileMeta, summarizeStructuredProfile(payload.structured_profile));
    setDebugMeta(selectors.jdAnalysisMeta, summarizeJdAnalysis(payload.jd_analysis));
    setDebugMeta(selectors.matchAnalysisMeta, summarizeMatchAnalysis(payload.match_analysis));
  };

  const resetOutputs = () => {
    renderResumePreview("");
    const changeLogNode = byId(selectors.changeLog);
    const followUpNode = byId(selectors.followUp);
    const structuredNode = byId(selectors.structuredProfile);
    const jdNode = byId(selectors.jdAnalysis);
    const matchNode = byId(selectors.matchAnalysis);

    if (changeLogNode) {
      changeLogNode.innerHTML = '<p class="empty-state">The rewrite log will appear here.</p>';
    }
    if (followUpNode) {
      followUpNode.innerHTML = '<p class="empty-state">Questions that require user confirmation will appear here.</p>';
    }
    if (structuredNode) {
      structuredNode.textContent = "{}";
    }
    if (jdNode) {
      jdNode.textContent = "{}";
    }
    if (matchNode) {
      matchNode.textContent = "{}";
    }
    resetDebugMeta();
  };

  const collectPayload = (form) => {
    const formData = new FormData(form);
    return {
      job_description: String(formData.get("job_description") || "").trim(),
      current_resume: String(formData.get("current_resume") || "").trim(),
      experience_materials_raw: String(formData.get("experience_materials_raw") || "").trim(),
      target_language: String(formData.get("target_language") || "zh").trim() || "zh",
      resume_style: String(formData.get("resume_style") || "balanced"),
      output_format: String(formData.get("output_format") || "markdown"),
    };
  };

  const validatePayload = (payload) => {
    if (!payload.job_description) {
      return "job_description is required.";
    }
    if (!payload.current_resume && !payload.current_resume_pdf) {
      return "current_resume text or a resume PDF is required.";
    }
    if (!payload.experience_materials_raw && !payload.experience_materials_docx) {
      return "experience_materials_raw text or a Word document is required.";
    }
    if (
      payload.current_resume_pdf &&
      payload.current_resume_pdf.type !== "application/pdf" &&
      !payload.current_resume_pdf.name.toLowerCase().endsWith(".pdf")
    ) {
      return "The uploaded resume file must be a PDF.";
    }
    if (
      payload.experience_materials_docx &&
      payload.experience_materials_docx.type !==
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document" &&
      !payload.experience_materials_docx.name.toLowerCase().endsWith(".docx")
    ) {
      return "The uploaded experience library file must be a .docx Word document.";
    }
    return null;
  };

  const buildRequestOptions = (form, payload) => {
    if (!payload.current_resume_pdf && !payload.experience_materials_docx) {
      const {
        current_resume_pdf: _unusedPdf,
        experience_materials_docx: _unusedDocx,
        ...jsonPayload
      } = payload;
      return {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(jsonPayload),
      };
    }

    const formData = new FormData(form);
    return {
      method: "POST",
      body: formData,
    };
  };

  const downloadTextFile = (filename, content, mimeType) => {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    URL.revokeObjectURL(url);
  };

  const updateMeteorInteraction = (clientX, clientY) => {
    for (const meteor of state.meteorNodes) {
      const rect = meteor.getBoundingClientRect();
      const centerX = rect.left + rect.width / 2;
      const centerY = rect.top + rect.height / 2;
      const dx = clientX - centerX;
      const dy = clientY - centerY;
      const distance = Math.hypot(dx, dy);

      if (distance <= 150) {
        const strength = 1 - distance / 150;
        const shiftX = Math.max(-8, Math.min(8, (-dx / 150) * 10 * strength));
        const shiftY = Math.max(-8, Math.min(8, (-dy / 150) * 10 * strength));
        meteor.classList.add("is-near");
        meteor.style.setProperty("--near-x", `${shiftX.toFixed(2)}px`);
        meteor.style.setProperty("--near-y", `${shiftY.toFixed(2)}px`);
      } else {
        meteor.classList.remove("is-near");
        meteor.style.setProperty("--near-x", "0px");
        meteor.style.setProperty("--near-y", "0px");
      }
    }
  };

  const clearMeteorInteraction = () => {
    for (const meteor of state.meteorNodes) {
      meteor.classList.remove("is-near");
      meteor.style.setProperty("--near-x", "0px");
      meteor.style.setProperty("--near-y", "0px");
    }
  };

  const initializeMeteorInteractions = () => {
    state.meteorNodes = Array.from(document.querySelectorAll(".tech-meteor"));
    if (state.meteorNodes.length === 0) {
      return;
    }

    window.addEventListener("pointermove", (event) => {
      updateMeteorInteraction(event.clientX, event.clientY);
    });

    window.addEventListener("pointerleave", clearMeteorInteraction);
    window.addEventListener("blur", clearMeteorInteraction);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    const form = event.currentTarget;
    const payload = {
      ...collectPayload(form),
      current_resume_pdf: getResumePdfFile(form),
      experience_materials_docx: getMaterialsDocxFile(form),
    };
    const validationMessage = validatePayload(payload);

    if (validationMessage) {
      setError(validationMessage);
      setStatus("Fill in the required fields before submitting.");
      return;
    }

    setError(null);
    setSubmitting(true);

    const startedAt = performance.now();

    try {
      const response = await fetch("/optimize_resume", buildRequestOptions(form, payload));

      const data = await response.json();

      if (!response.ok) {
        const errorCode = data.error_code ? `[${data.error_code}] ` : "";
        throw new Error(`${errorCode}${data.message || "Request failed."}`);
      }

      state.lastResult = data;
      state.lastError = null;
      renderResult(data);

      const elapsedMs = Math.round(performance.now() - startedAt);
      setStatus(`Completed successfully in ${elapsedMs} ms.`);
    } catch (error) {
      state.lastError = error instanceof Error ? error.message : "Unknown request error.";
      setError(state.lastError);
      setStatus("The request failed. Review the error banner and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopyResume = async () => {
    if (!state.lastResult?.optimized_resume) {
      setStatus("Nothing to copy yet.");
      return;
    }
    try {
      await navigator.clipboard.writeText(state.lastResult.optimized_resume);
      setStatus("optimized_resume copied to clipboard.");
    } catch {
      setError("Clipboard copy failed. You can still copy the text manually from the resume preview.");
      setStatus("Clipboard copy failed.");
    }
  };

  const copyJsonFromNode = async (nodeSelector, successMessage) => {
    const node = byId(nodeSelector);
    if (!node) {
      return;
    }
    try {
      await navigator.clipboard.writeText(node.textContent || "");
      setStatus(successMessage);
    } catch {
      setError("Clipboard copy failed. You can still copy the JSON manually from the debug panel.");
      setStatus("Clipboard copy failed.");
    }
  };

  const handleFillSample = () => {
    const form = byId(selectors.form);
    if (!form) {
      return;
    }

    for (const [name, value] of Object.entries(SAMPLE_INPUTS)) {
      const field = form.elements.namedItem(name);
      if (field) {
        field.value = value;
      }
    }

    setError(null);
    setStatus("Sample inputs filled. You can submit directly or edit before running.");
  };

  const handleClearForm = () => {
    const form = byId(selectors.form);
    if (!form) {
      return;
    }

    form.reset();
    const targetLanguage = form.elements.namedItem("target_language");
    const resumeStyle = form.elements.namedItem("resume_style");
    const outputFormat = form.elements.namedItem("output_format");
    if (targetLanguage) {
      targetLanguage.value = "zh";
    }
    if (resumeStyle) {
      resumeStyle.value = "balanced";
    }
    if (outputFormat) {
      outputFormat.value = "markdown";
    }

    state.lastResult = null;
    state.lastError = null;
    setError(null);
    resetOutputs();
    setStatus("Form cleared. Paste new content or fill the sample again.");
  };

  const handleDownloadResume = () => {
    if (!state.lastResult?.optimized_resume) {
      setStatus("Nothing to download yet.");
      return;
    }
    downloadTextFile("optimized_resume.md", state.lastResult.optimized_resume, "text/markdown;charset=utf-8");
    setStatus("optimized_resume.md downloaded.");
  };

  const handleExportJson = () => {
    if (!state.lastResult) {
      setStatus("No JSON result available yet.");
      return;
    }
    downloadTextFile(
      "resume_agent_result.json",
      JSON.stringify(state.lastResult, null, 2),
      "application/json;charset=utf-8",
    );
    setStatus("resume_agent_result.json downloaded.");
  };

  const initialize = () => {
    const form = byId(selectors.form);
    if (!form) {
      return;
    }

    const fillSampleButton = byId(selectors.fillSampleButton);
    const clearFormButton = byId(selectors.clearFormButton);
    const copyButton = byId(selectors.copyButton);
    const downloadResumeButton = byId(selectors.downloadResumeButton);
    const exportJsonButton = byId(selectors.exportJsonButton);
    const copyStructuredProfileButton = byId(selectors.copyStructuredProfile);
    const copyJdAnalysisButton = byId(selectors.copyJdAnalysis);
    const copyMatchAnalysisButton = byId(selectors.copyMatchAnalysis);

    form.addEventListener("submit", handleSubmit);

    if (fillSampleButton) {
      fillSampleButton.addEventListener("click", handleFillSample);
    }
    if (clearFormButton) {
      clearFormButton.addEventListener("click", handleClearForm);
    }
    if (copyButton) {
      copyButton.addEventListener("click", handleCopyResume);
    }
    if (downloadResumeButton) {
      downloadResumeButton.addEventListener("click", handleDownloadResume);
    }
    if (exportJsonButton) {
      exportJsonButton.addEventListener("click", handleExportJson);
    }
    if (copyStructuredProfileButton) {
      copyStructuredProfileButton.addEventListener("click", () =>
        copyJsonFromNode(selectors.structuredProfile, "structured_profile copied to clipboard."),
      );
    }
    if (copyJdAnalysisButton) {
      copyJdAnalysisButton.addEventListener("click", () =>
        copyJsonFromNode(selectors.jdAnalysis, "jd_analysis copied to clipboard."),
      );
    }
    if (copyMatchAnalysisButton) {
      copyMatchAnalysisButton.addEventListener("click", () =>
        copyJsonFromNode(selectors.matchAnalysis, "match_analysis copied to clipboard."),
      );
    }

    initializeMeteorInteractions();
    setSubmitting(false);
    resetOutputs();
    setStatus("Ready to submit. You can also fill the sample inputs to test the full pipeline quickly.");
    window.resumeAgentFrontendState = state;
  };

  window.addEventListener("DOMContentLoaded", initialize);
})();
