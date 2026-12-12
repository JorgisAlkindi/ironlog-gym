// IronLog Frontend Helpers: CSRF, Toasts, Chart.js, Program Modal, Active Workout & Rest Timer

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute("content") : "";
}

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const colors = {
    success: "bg-emerald-950/95 border-emerald-500/60 text-emerald-200",
    pr: "bg-amber-950/95 border-amber-400 text-amber-200 font-semibold",
    error: "bg-rose-950/95 border-rose-500/60 text-rose-200",
    info: "bg-slate-900/95 border-slate-700 text-slate-200",
  };

  const el = document.createElement("div");
  el.className = `pointer-events-auto px-4 py-3 rounded-xl border shadow-lg text-sm transition-opacity duration-300 ${colors[type] || colors.info}`;
  el.textContent = message;
  container.appendChild(el);

  setTimeout(() => {
    el.style.opacity = "0";
    setTimeout(() => el.remove(), 300);
  }, 3800);
}

// ---------------------------------------------------------------------------
// Dashboard Progressive Overload Chart (Chart.js)
// ---------------------------------------------------------------------------
(function initDashboardChart() {
  const canvas = document.getElementById("progressChart");
  if (!canvas || typeof Chart === "undefined") return;

  let currentPoints = window.__INITIAL_PROGRESS__ || [];
  let currentMetric = "max_weight";
  let chartInstance = null;

  const selectEl = document.getElementById("progress-exercise-select");
  const metaEl = document.getElementById("chart-meta");
  const metricBtns = document.querySelectorAll(".metric-btn");

  const metricLabels = {
    max_weight: "Beban Maksimal (kg)",
    est_1rm: "Estimasi 1RM (kg)",
    total_volume: "Total Volume (kg)",
  };

  function renderChart() {
    const labels = currentPoints.map((p) => p.date);
    const values = currentPoints.map((p) => p[currentMetric]);

    if (chartInstance) {
      chartInstance.destroy();
    }

    const ctx = canvas.getContext("2d");
    const gradient = ctx.createLinearGradient(0, 0, 0, 260);
    gradient.addColorStop(0, "rgba(16, 185, 129, 0.35)");
    gradient.addColorStop(1, "rgba(16, 185, 129, 0.0)");

    chartInstance = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: metricLabels[currentMetric],
            data: values,
            borderColor: "#10b981",
            backgroundColor: gradient,
            borderWidth: 2.5,
            pointBackgroundColor: "#34d399",
            pointBorderColor: "#0f172a",
            pointRadius: 4,
            pointHoverRadius: 6,
            fill: true,
            tension: 0.25,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: "#0f172a",
            borderColor: "#334155",
            borderWidth: 1,
            titleColor: "#f8fafc",
            bodyColor: "#34d399",
            callbacks: {
              afterBody(items) {
                const idx = items[0]?.dataIndex;
                if (idx === undefined) return "";
                const pt = currentPoints[idx];
                return `Set: ${pt.total_sets} | Rep terbaik: ${pt.best_reps} | Volume: ${pt.total_volume} kg`;
              },
            },
          },
        },
        scales: {
          x: {
            grid: { color: "rgba(51, 65, 85, 0.35)" },
            ticks: { color: "#94a3b8", font: { size: 11 } },
          },
          y: {
            beginAtZero: false,
            grid: { color: "rgba(51, 65, 85, 0.35)" },
            ticks: { color: "#94a3b8", font: { size: 11 } },
          },
        },
      },
    });

    if (metaEl) {
      if (currentPoints.length === 0) {
        metaEl.innerHTML = "<span>Belum ada riwayat set untuk gerakan ini.</span>";
      } else {
        const first = currentPoints[0][currentMetric];
        const latest = currentPoints[currentPoints.length - 1][currentMetric];
        const diff = +(latest - first).toFixed(1);
        const sign = diff > 0 ? `+${diff}` : `${diff}`;
        metaEl.innerHTML = `
          <span>Sesi tercatat: <strong class="text-white">${currentPoints.length}</strong></span>
          <span>Terbaru: <strong class="text-emerald-400">${latest} kg</strong></span>
          <span>Perubahan: <strong class="${diff >= 0 ? "text-emerald-400" : "text-rose-400"}">${sign} kg</strong></span>
        `;
      }
    }
  }

  async function loadExercise(exerciseName) {
    try {
      const res = await fetch(`/api/progress?exercise=${encodeURIComponent(exerciseName)}`);
      if (!res.ok) return;
      const data = await res.json();
      currentPoints = data.points || [];
      renderChart();
    } catch (err) {
      console.error(err);
    }
  }

  if (selectEl) {
    selectEl.addEventListener("change", () => loadExercise(selectEl.value));
  }

  metricBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      currentMetric = btn.dataset.metric;
      metricBtns.forEach((b) => {
        b.classList.remove("bg-emerald-500", "text-slate-950", "font-semibold");
        b.classList.add("text-slate-400");
      });
      btn.classList.add("bg-emerald-500", "text-slate-950", "font-semibold");
      btn.classList.remove("text-slate-400");
      renderChart();
    });
  });

  renderChart();
})();

// ---------------------------------------------------------------------------
// Programs Modal (Create / Edit Template Split)
// ---------------------------------------------------------------------------
function addTemplateExerciseRow(data = {}) {
  const container = document.getElementById("template-exercises-list");
  if (!container) return;

  const row = document.createElement("div");
  row.className = "grid grid-cols-12 gap-2 items-center bg-slate-950 border border-slate-800 rounded-xl p-2.5";
  row.innerHTML = `
    <div class="col-span-12 sm:col-span-5">
      <input type="text" name="exercise_name[]" list="known-exercises-list" required
             value="${escapeHtml(data.name || "")}" placeholder="Nama gerakan"
             class="w-full min-h-[38px] px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500">
    </div>
    <div class="col-span-5 sm:col-span-3">
      <input type="text" name="muscle_group[]"
             value="${escapeHtml(data.muscle_group || "")}" placeholder="Otot"
             class="w-full min-h-[38px] px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500">
    </div>
    <div class="col-span-3 sm:col-span-1">
      <input type="number" name="target_sets[]" min="1" value="${data.target_sets || 3}" title="Target Set"
             class="w-full min-h-[38px] px-1.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-center text-white focus:outline-none focus:border-emerald-500">
    </div>
    <div class="col-span-3 sm:col-span-2">
      <input type="text" name="target_reps[]" value="${escapeHtml(data.target_reps || "8-12")}" title="Target Rep"
             class="w-full min-h-[38px] px-2 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-center text-white focus:outline-none focus:border-emerald-500">
    </div>
    <div class="col-span-1 text-right">
      <button type="button" onclick="this.closest('.grid').remove()"
              class="text-rose-400 hover:text-rose-300 text-lg leading-none px-1" title="Hapus baris">&times;</button>
    </div>
  `;
  container.appendChild(row);
}

function openProgramModal() {
  const modal = document.getElementById("program-modal");
  const form = document.getElementById("program-form");
  const title = document.getElementById("program-modal-title");
  const list = document.getElementById("template-exercises-list");
  if (!modal || !form || !list) return;

  title.textContent = "Buat Template Split Baru";
  form.action = "/programs";
  document.getElementById("tpl-name").value = "";
  document.getElementById("tpl-notes").value = "";
  list.innerHTML = "";
  addTemplateExerciseRow();
  addTemplateExerciseRow();
  modal.classList.remove("hidden");
}

async function editProgramModal(templateId) {
  const modal = document.getElementById("program-modal");
  const form = document.getElementById("program-form");
  const title = document.getElementById("program-modal-title");
  const list = document.getElementById("template-exercises-list");
  if (!modal || !form || !list) return;

  try {
    const res = await fetch(`/api/programs/${templateId}`);
    if (!res.ok) {
      showToast("Gagal memuat program.", "error");
      return;
    }
    const tpl = await res.json();
    title.textContent = `Edit Program: ${tpl.name}`;
    form.action = `/programs/${templateId}/edit`;
    document.getElementById("tpl-name").value = tpl.name || "";
    document.getElementById("tpl-notes").value = tpl.notes || "";
    list.innerHTML = "";
    (tpl.exercises || []).forEach((ex) => addTemplateExerciseRow(ex));
    if ((tpl.exercises || []).length === 0) {
      addTemplateExerciseRow();
    }
    modal.classList.remove("hidden");
  } catch (err) {
    showToast("Terjadi kesalahan jaringan.", "error");
  }
}

function closeProgramModal() {
  const modal = document.getElementById("program-modal");
  if (modal) modal.classList.add("hidden");
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

// ---------------------------------------------------------------------------
// Active Workout: Quick Input Steppers, Set Logging, Exercise Add, Rest Timer
// ---------------------------------------------------------------------------
function adjustInput(btn, delta, minVal) {
  const input = btn.parentElement.querySelector("input");
  if (!input) return;
  const current = parseFloat(input.value) || 0;
  const next = Math.max(minVal, Math.round((current + delta) * 10) / 10);
  input.value = next;
}

(function initActiveWorkout() {
  const root = document.getElementById("active-workout-root");
  if (!root) return;
  const workoutId = root.dataset.workoutId;

  // Rest Timer state persisted in localStorage
  const STORAGE_KEY = "ironlog_rest_timer";
  const displayEl = document.getElementById("timer-display");
  const toggleBtn = document.getElementById("timer-toggle-btn");
  const resetBtn = document.getElementById("timer-reset-btn");
  const plus15Btn = document.getElementById("timer-plus15");
  const presetBtns = document.querySelectorAll(".timer-preset");
  const autoStartCheckbox = document.getElementById("auto-start-timer");

  let defaultSeconds = 90;
  let remainingSeconds = 90;
  let endTimestamp = null; // ms when running
  let intervalId = null;

  function loadTimerState() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (!saved) return;
      if (saved.defaultSeconds) defaultSeconds = saved.defaultSeconds;
      if (saved.endTimestamp) {
        const diff = Math.ceil((saved.endTimestamp - Date.now()) / 1000);
        if (diff > 0) {
          endTimestamp = saved.endTimestamp;
          remainingSeconds = diff;
          startTicking();
        } else {
          remainingSeconds = defaultSeconds;
          endTimestamp = null;
        }
      } else if (typeof saved.remainingSeconds === "number") {
        remainingSeconds = saved.remainingSeconds;
      }
    } catch (_) {}
  }

  function saveTimerState() {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ defaultSeconds, remainingSeconds, endTimestamp })
      );
    } catch (_) {}
  }

  function formatMMSS(sec) {
    const s = Math.max(0, Math.floor(sec));
    const mm = String(Math.floor(s / 60)).padStart(2, "0");
    const ss = String(s % 60).padStart(2, "0");
    return `${mm}:${ss}`;
  }

  function renderTimer() {
    if (!displayEl) return;
    displayEl.textContent = formatMMSS(remainingSeconds);
    if (toggleBtn) {
      toggleBtn.textContent = endTimestamp ? "Jeda" : "Mulai";
    }
    if (remainingSeconds <= 5 && endTimestamp) {
      displayEl.classList.remove("text-emerald-400");
      displayEl.classList.add("text-amber-400");
    } else {
      displayEl.classList.add("text-emerald-400");
      displayEl.classList.remove("text-amber-400");
    }
  }

  function playBeep() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      [0, 0.22].forEach((offset) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = 880;
        gain.gain.setValueAtTime(0.18, ctx.currentTime + offset);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + offset + 0.18);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(ctx.currentTime + offset);
        osc.stop(ctx.currentTime + offset + 0.18);
      });
    } catch (_) {}
    if (navigator.vibrate) {
      navigator.vibrate([200, 100, 200]);
    }
  }

  function stopTicking() {
    if (intervalId) {
      clearInterval(intervalId);
      intervalId = null;
    }
  }

  function startTicking() {
    stopTicking();
    intervalId = setInterval(() => {
      if (!endTimestamp) return;
      const diff = Math.ceil((endTimestamp - Date.now()) / 1000);
      if (diff <= 0) {
        remainingSeconds = 0;
        endTimestamp = null;
        stopTicking();
        renderTimer();
        saveTimerState();
        playBeep();
        showToast("Waktu istirahat selesai! Siap untuk set berikutnya.", "success");
        setTimeout(() => {
          if (!endTimestamp && remainingSeconds === 0) {
            remainingSeconds = defaultSeconds;
            renderTimer();
            saveTimerState();
          }
        }, 2500);
      } else {
        remainingSeconds = diff;
        renderTimer();
      }
    }, 250);
  }

  function startTimer(secondsOverride = null) {
    if (secondsOverride !== null) {
      remainingSeconds = secondsOverride;
    } else if (remainingSeconds <= 0) {
      remainingSeconds = defaultSeconds;
    }
    endTimestamp = Date.now() + remainingSeconds * 1000;
    saveTimerState();
    renderTimer();
    startTicking();
  }

  function pauseTimer() {
    if (endTimestamp) {
      remainingSeconds = Math.max(0, Math.ceil((endTimestamp - Date.now()) / 1000));
      endTimestamp = null;
    }
    stopTicking();
    saveTimerState();
    renderTimer();
  }

  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      if (endTimestamp) pauseTimer();
      else startTimer();
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      pauseTimer();
      remainingSeconds = defaultSeconds;
      saveTimerState();
      renderTimer();
    });
  }

  if (plus15Btn) {
    plus15Btn.addEventListener("click", () => {
      remainingSeconds += 15;
      if (endTimestamp) {
        endTimestamp += 15000;
      }
      saveTimerState();
      renderTimer();
    });
  }

  presetBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const sec = parseInt(btn.dataset.seconds, 10) || 90;
      defaultSeconds = sec;
      presetBtns.forEach((b) => {
        b.classList.remove("border-emerald-500/60", "text-emerald-300");
        b.classList.add("border-slate-800", "text-slate-300");
      });
      btn.classList.add("border-emerald-500/60", "text-emerald-300");
      btn.classList.remove("border-slate-800", "text-slate-300");
      startTimer(sec);
    });
  });

  loadTimerState();
  renderTimer();

  // Attach log-set handlers dynamically
  function attachSetFormHandler(form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const exId = form.dataset.exerciseId;
      const weight = parseFloat(form.querySelector('input[name="weight"]').value);
      const reps = parseInt(form.querySelector('input[name="reps"]').value, 10);

      if (Number.isNaN(weight) || Number.isNaN(reps) || reps <= 0) {
        showToast("Masukkan beban dan repetisi yang valid.", "error");
        return;
      }

      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;

      try {
        const res = await fetch(`/api/workouts/${workoutId}/sets`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": getCsrfToken(),
          },
          body: JSON.stringify({ exercise_id: exId, weight, reps }),
        });
        const data = await res.json();
        if (!res.ok) {
          showToast(data.error || "Gagal menyimpan set.", "error");
          return;
        }

        const card = form.closest(".exercise-card");
        const tbody = card.querySelector(".sets-tbody");
        const emptyRow = tbody.querySelector(".empty-set-row");
        if (emptyRow) emptyRow.remove();

        const s = data.set;
        const prBadge = data.is_pr
          ? '<span class="ml-1.5 px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 text-[10px] font-bold">NEW PR!</span>'
          : "";

        const tr = document.createElement("tr");
        tr.dataset.setId = s.id;
        tr.innerHTML = `
          <td class="py-2.5 pr-2 font-semibold text-slate-300">#${s.set_number}</td>
          <td class="py-2.5 px-2 font-bold text-white">${s.weight} kg ${prBadge}</td>
          <td class="py-2.5 px-2 text-slate-200">${s.reps}</td>
          <td class="py-2.5 px-2 text-xs text-slate-400">${s.volume} kg</td>
          <td class="py-2.5 pl-2 text-right">
            <button type="button" onclick="deleteLoggedSet(${s.id}, this)"
                    class="text-xs text-rose-400 hover:text-rose-300 px-2 py-1 rounded">Hapus</button>
          </td>
        `;
        tbody.appendChild(tr);

        const totalSetsEl = document.getElementById("session-total-sets");
        const totalVolEl = document.getElementById("session-total-volume");
        if (totalSetsEl) totalSetsEl.textContent = data.total_sets;
        if (totalVolEl) totalVolEl.textContent = Math.round(data.total_volume).toLocaleString();

        if (data.is_pr) {
          showToast(`REKOR BARU (PR)! ${s.exercise_name}: ${s.weight} kg x ${s.reps}`, "pr");
        } else {
          showToast(`Set #${s.set_number} dicatat (${s.weight} kg x ${s.reps})`, "success");
        }

        if (autoStartCheckbox && autoStartCheckbox.checked) {
          startTimer(defaultSeconds);
        }
      } catch (err) {
        showToast("Gagal terhubung ke server.", "error");
      } finally {
        submitBtn.disabled = false;
      }
    });
  }

  document.querySelectorAll(".log-set-form").forEach(attachSetFormHandler);

  // Add Exercise Form
  const addExForm = document.getElementById("add-exercise-form");
  if (addExForm) {
    addExForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const formData = new FormData(addExForm);
      const payload = {
        name: formData.get("name"),
        muscle_group: formData.get("muscle_group"),
        target_reps: formData.get("target_reps") || "8-12",
      };

      try {
        const res = await fetch(`/api/workouts/${workoutId}/exercises`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": getCsrfToken(),
          },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) {
          showToast(data.error || "Gagal menambah gerakan.", "error");
          return;
        }
        window.location.reload();
      } catch (err) {
        showToast("Gagal menambah gerakan.", "error");
      }
    });
  }
})();

async function deleteLoggedSet(setId, btn) {
  try {
    const res = await fetch(`/api/sets/${setId}`, {
      method: "DELETE",
      headers: { "X-CSRF-Token": getCsrfToken() },
    });
    if (!res.ok) {
      showToast("Gagal menghapus set.", "error");
      return;
    }
    const tbody = btn.closest("tbody");
    btn.closest("tr").remove();
    // Renumber visible rows
    const rows = tbody.querySelectorAll("tr");
    if (rows.length === 0) {
      tbody.innerHTML =
        '<tr class="empty-set-row"><td colspan="5" class="py-3 text-center text-xs text-slate-500">Belum ada set tercatat untuk gerakan ini.</td></tr>';
    } else {
      rows.forEach((r, idx) => {
        const cell = r.querySelector("td");
        if (cell) cell.textContent = `#${idx + 1}`;
      });
    }
    showToast("Set dihapus.", "info");
  } catch (err) {
    showToast("Terjadi kesalahan jaringan.", "error");
  }
}

async function removeWorkoutExercise(exerciseId, btn) {
  if (!confirm("Hapus gerakan ini beserta seluruh setnya?")) return;
  try {
    const res = await fetch(`/api/exercises/${exerciseId}`, {
      method: "DELETE",
      headers: { "X-CSRF-Token": getCsrfToken() },
    });
    if (!res.ok) {
      showToast("Gagal menghapus gerakan.", "error");
      return;
    }
    btn.closest(".exercise-card").remove();
    showToast("Gerakan dihapus.", "info");
  } catch (err) {
    showToast("Terjadi kesalahan jaringan.", "error");
  }
}
