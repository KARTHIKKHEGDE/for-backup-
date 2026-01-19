# 🚦 Quick Start: RL-Based Traffic Control System

## 🚀 How to Run Backend (Start Here!)

### 1. Activate Virtual Environment
```bash
# Windows
.venv\Scripts\activate
```


$env:PYTHONPATH='.'; python api/main.py




### 2. Run Backend Server (Required for Web UI)
This starts the FASTAPI server that powers the frontend dashboard.
```bash
$env:PYTHONPATH='backend'; python backend/api/main.py
```
*Note: We add 'backend' to PYTHONPATH so it can find its modules.*

### 3. Alternative: Run CLI Simulation (No Web UI)
```bash
python backend/main.py
```

### 4. Monitor Comparison Live
```bash
python backend/monitor_comparison.py
```

---

## ✅ What Changed: Model-Based Control

**OLD Heuristic Agent** (Manual rules) → **REPLACED**
**NEW RL Agent** (Deep Learning Model)

The agent now uses a **Deep Q-Network (DQN)** to make decisions based on the exact state of traffic.

---

## 🧠 RL Agent Architecture

### State Vector (80 Inputs)
The agent sees the intersection as an 80-dimensional vector:
- **8 Lane Groups:** (West, West-Left, North, North-Left, East, East-Left, South, South-Left)
- **10 Distance Cells per Lane:** Segments from 0m to >400m
- **Value:** 1.0 if vehicle present, 0.0 if empty

### Decision Making
- **Input:** 80 float values representing traffic position
- **Model:** 4-Layer Neural Network (80 → 400 → 400 → 400 → 4)
- **Output:** Q-Values for 4 possible Green Phases
- **Action:** Selects phase with highest Q-Value

---

## 📊 New Metrics You'll See

```json
{
  "phase_changes": 42,           // Total intelligent switches made
  "total_switches": 45,          // Total switches (including yellow)
  "avg_wait_time": 28.5,         // Average seconds a car waits
  "total_arrived": 150           // Total throughput
}
```

---

## 🔧 How to Test

### 1. Visual Test
- Run the simulation with GUI enabled.
- Watch how the RL agent (Right window) adapts to traffic compared to Fixed Timer (Left window).
- RL should switch phases *faster* when lanes are empty and *hold* green longer when queues are long.

### 2. Verify Model Loading
Check the console output for:
```
✅ Model loaded successfully from .../trained_model.h5
```
If the model is missing, it will use a fallback (Random/Cyclic) mode.

---

## 🆚 Fixed vs RL Agent

| Feature | Fixed Timer (30s) | RL Agent (Deep Learning) |
|---------|-------------------|--------------------------|
| **Decision Basis** | Rigid Clock | Real-time Traffic State (80 inputs) |
| **Empty Lanes** | Wastes full green time | Switches immediately (Learned behavior) |
| **Heavy Traffic** | Cuts off flow at 30s | Extends green to clear queue |
| **Adaptability** | None | High (Generalized from training) |

---

## 📝 Files Modified

1. ✅ `backend/rl_agent.py` - **NEW** Model-based agent implementation
2. ✅ `backend/model.py` - **NEW** Model wrapper and loader
3. ✅ `backend/controllers/dual_simulation_manager.py` - Updated to use `RLAgent`
4. ✅ `REFACTORING_SUMMARY.md` - Details of the migration
5. ✅ `RL_VS_FIXED.md` - Comparison documentation

---

## 🐛 Troubleshooting

### Model Not Found
```
⚠️ Model file not found: .../trained_model.h5
```
**Fix:** Ensure `backend/model/trained_model.h5` exists. If not, the agent runs in fallback mode.

### Dependencies Missing
```
ModuleNotFoundError: No module named 'tensorflow'
```
**Fix:**
```bash
pip install -r backend/requirements.txt
```

### Simulation Crashes
If SUMO crashes, check `sumo_rl.log` for details. Ensure you are not running two instances on the same port.

---

## 🎉 Success Checklist

- [ ] Backend running (`python -m api.main`)
- [ ] Comparison monitor showing active data
- [ ] "Model-Based Decisions" count increasing
- [ ] RL Agent clearly outperforming Fixed Timer in wait times
