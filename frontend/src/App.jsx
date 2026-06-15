import { useState, useEffect, useCallback, createContext, useContext } from "react";
import {
  createTheme, ThemeProvider, CssBaseline,
  Box, Typography, Button, IconButton, TextField, Select, MenuItem,
  FormControl, InputLabel, Chip, Avatar, Divider,
  Dialog, DialogTitle, DialogContent, DialogActions,
  Snackbar, Alert, CircularProgress, Tooltip,
  Card, CardContent, Tabs, Tab, Badge,
  LinearProgress, InputAdornment, Autocomplete,
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Paper,
} from "@mui/material";
import {
  Login, PersonAdd, Logout, WorkspacePremium, Add,
  Group, CalendarMonth, CheckCircle, ContentCopy,
  Refresh, KeyboardArrowRight, Lock, Email, Person,
  Business, Schedule, Visibility, VisibilityOff,
  ChevronLeft, ChevronRight, BookOnline, Edit, Save, Cancel,
  MeetingRoom, DirectionsCar, Weekend, Inventory,
} from "@mui/icons-material";

const theme = createTheme({
  palette: {
    mode: "dark",
    primary: { main: "#00BCD4" },
    secondary: { main: "#FF6F00" },
    background: { default: "#0D1117", paper: "#161B22" },
    text: { primary: "#E6EDF3", secondary: "#8B949E" },
    divider: "#30363D",
  },
  typography: {
    fontFamily: '"IBM Plex Mono","IBM Plex Sans",monospace',
    h5: { fontFamily: '"IBM Plex Sans",sans-serif', fontWeight: 700 },
    h6: { fontFamily: '"IBM Plex Sans",sans-serif', fontWeight: 600 },
    button: { fontFamily: '"IBM Plex Mono",monospace', textTransform: "none", letterSpacing: "0.03em" },
  },
  shape: { borderRadius: 6 },
  components: {
    MuiCard: { styleOverrides: { root: { border: "1px solid #30363D", backgroundImage: "none" } } },
    MuiButton: {
      styleOverrides: {
        root: { borderRadius: 4 },
        containedPrimary: { background: "linear-gradient(135deg,#00ACC1,#00BCD4)", "&:hover": { background: "linear-gradient(135deg,#00BCD4,#4DD0E1)" } },
      },
    },
    MuiTextField: {
      styleOverrides: {
        root: {
          "& .MuiOutlinedInput-root": {
            fontFamily: '"IBM Plex Mono",monospace', fontSize: "0.875rem",
            "& fieldset": { borderColor: "#30363D" },
            "&:hover fieldset": { borderColor: "#484F58" },
            "&.Mui-focused fieldset": { borderColor: "#00BCD4" },
          },
        },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        head: { color: "#8B949E", fontFamily: '"IBM Plex Mono",monospace', fontSize: "0.7rem", letterSpacing: "0.08em", textTransform: "uppercase", borderBottom: "1px solid #30363D" },
        body: { borderBottom: "1px solid #21262D", fontSize: "0.82rem" },
      },
    },
  },
});

const AUTH_URL = "";
const BOOK_URL = "";

const api = {
  async req(base, path, method = "GET", body = null, token = null) {
    const h = { "Content-Type": "application/json" };
    if (token) h["Authorization"] = `Bearer ${token}`;
    const r = await fetch(`${base}${path}`, { method, headers: h, body: body ? JSON.stringify(body) : undefined });
    if (!r.ok) { const e = await r.json().catch(() => ({ detail: r.statusText })); throw new Error(e.detail || "Error"); }
    return r.status === 204 ? null : r.json();
  },
  login(u, p) {
    const f = new URLSearchParams({ username: u, password: p });
    return fetch(`${AUTH_URL}/auth/token`, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: f })
      .then(async r => { if (!r.ok) { const e = await r.json(); throw new Error(e.detail || "Login failed"); } return r.json(); });
  },
  register: d => api.req(AUTH_URL, "/auth/register", "POST", d),
  me: t => api.req(AUTH_URL, "/auth/users/me/", "GET",  null, t),
  updateMe: (d, t) => api.req(AUTH_URL, "/auth/users/me/", "PATCH", d, t),
  createWs: (d, t) => api.req(BOOK_URL, "/api/v1/workspaces", "POST", d, t),
  joinWs: (d, t) => api.req(BOOK_URL, "/api/v1/workspaces/join","POST", d, t),
  wsStatus: (id, t) => api.req(BOOK_URL, `/api/v1/workspaces/${id}/status`, "GET", null, t),
  wsMembers: (id, t) => api.req(BOOK_URL, `/api/v1/workspaces/${id}/members`, "GET", null, t),
  addResource: (id,d,t) => api.req(BOOK_URL, `/api/v1/workspaces/${id}/resources`,"POST",d,t),
  book: (d, t) => api.req(BOOK_URL, "/api/v1/bookings", "POST", d, t),
  myBookings: t => api.req(BOOK_URL, "/api/v1/bookings/my", "GET", null, t),
  kickMember: (wsId, username, t) => api.req(BOOK_URL, `/api/v1/workspaces/${wsId}/members/${username}`, "DELETE", null, t),
};

const AuthCtx  = createContext(null);
const SnackCtx = createContext(null);
const useAuth  = () => useContext(AuthCtx);
const useSnack = () => useContext(SnackCtx);

function SnackProvider({ children }) {
  const [s, setS] = useState({ open: false, msg: "", sev: "success" });
  const notify = (msg, sev = "success") => setS({ open: true, msg, sev });
  return (
    <SnackCtx.Provider value={notify}>
      {children}
      <Snackbar open={s.open} autoHideDuration={3500} onClose={() => setS(p => ({ ...p, open: false }))}
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}>
        <Alert severity={s.sev} variant="filled" onClose={() => setS(p => ({ ...p, open: false }))}
          sx={{ fontFamily: '"IBM Plex Mono",monospace', fontSize: "0.8rem" }}>
          {s.msg}
        </Alert>
      </Snackbar>
    </SnackCtx.Provider>
  );
}

function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("token"));
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!!localStorage.getItem("token"));

  const saveTokens = (access, refresh) => {
    localStorage.setItem("token", access);
    localStorage.setItem("refresh_token", refresh);
    setToken(access);
  };

  const clearTokens = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("refresh_token");
    localStorage.removeItem("workspaces");
    setToken(null);
    setUser(null);
  };

  const tryRefresh = useCallback(async () => {
    const rt = localStorage.getItem("refresh_token");
    if (!rt) { clearTokens(); return null; }
    try {
      const data = await api.req(AUTH_URL, `/auth/refresh?refresh_token=${encodeURIComponent(rt)}`, "POST");
      saveTokens(data.access_token, data.refresh_token);
      return data.access_token;
    } catch {
      clearTokens();
      return null;
    }
  }, []);

  const loadUser = useCallback(async (t) => {
    try {
      const u = await api.me(t);
      setUser(u);
    } catch (e) {
      const newToken = await tryRefresh();
      if (newToken) {
        try { setUser(await api.me(newToken)); } catch { clearTokens(); }
      }
    } finally {
      setLoading(false);
    }
  }, [tryRefresh]);

  useEffect(() => { if (token) loadUser(token); else setLoading(false); }, [token, loadUser]);

  useEffect(() => {
    if (!token) return;
    try {
      const { exp } = JSON.parse(atob(token.split(".")[1]));
      const msUntilExpiry = exp * 1000 - Date.now();
      const msUntilRefresh = msUntilExpiry - 60_000; 
      if (msUntilRefresh <= 0) { tryRefresh(); return; }
      const tid = setTimeout(tryRefresh, msUntilRefresh);
      return () => clearTimeout(tid);
    } catch { /* malformed token */ }
  }, [token, tryRefresh]);

  const login = async (username, password) => {
    const data = await api.login(username, password);
    saveTokens(data.access_token, data.refresh_token);
    const me = await api.me(data.access_token);
    setUser(me);
  };

  const logout    = clearTokens;
  const refreshUser = async () => { if (token) await loadUser(token); };

  return <AuthCtx.Provider value={{ token, user, login, logout, loading, refreshUser }}>{children}</AuthCtx.Provider>;
}

const RES_CFG = {
  room: { label: "Переговорная", color: "#00BCD4", Icon: MeetingRoom },
  desk: { label: "Рабочее место", color: "#4CAF50", Icon: Weekend },
  equipment: { label: "Оборудование", color: "#FF9800", Icon: Inventory },
  parking: { label: "Парковка", color: "#9C27B0", Icon: DirectionsCar },
  other: { label: "Другое", color: "#607D8B", Icon: Business },
};

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function AuthPage() {
  const [tab, setTab] = useState(0);
  const { login } = useAuth();
  const notify = useSnack();
  const [lf, setLf] = useState({ username: "", password: "" });
  const [rf, setRf] = useState({ username: "", email: "", full_name: "", password: "" });
  const [rfErr, setRfErr] = useState({});
  const [busy, setBusy] = useState(false);
  const [show, setShow] = useState(false);

  const validateReg = () => {
    const e = {};
    if (!rf.username.trim()) e.username = "Обязательное поле";
    if (!EMAIL_RE.test(rf.email)) e.email    = "Некорректный email";
    if (rf.password.length < 8) e.password = "Минимум 8 символов";
    setRfErr(e);
    return Object.keys(e).length === 0;
  };

  const doLogin = async () => {
    if (!lf.username || !lf.password) return;
    setBusy(true);
    try { await login(lf.username, lf.password); notify("Добро пожаловать!"); }
    catch (e) { notify(e.message, "error"); }
    finally { setBusy(false); }
  };
  const doReg = async () => {
    if (!validateReg()) return;
    setBusy(true);
    try { await api.register(rf); notify("Аккаунт создан — войдите"); setTab(0); }
    catch (e) { notify(e.message, "error"); }
    finally { setBusy(false); }
  };

  return (
    <Box sx={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center",
      background: "radial-gradient(ellipse at 20% 50%,#00BCD408,transparent 60%),#0D1117" }}>
      <Box sx={{ width: 420 }}>
        <Box sx={{ mb: 4, textAlign: "center" }}>
          <Box sx={{ display: "inline-flex", alignItems: "center", gap: 1.5,
            border: "1px solid #30363D", borderRadius: 2, px: 2.5, py: 1.5, background: "#161B22" }}>
            <CalendarMonth sx={{ color: "#00BCD4", fontSize: 28 }} />
            <Typography variant="h5" sx={{ color: "#E6EDF3" }}>
              book<span style={{ color: "#00BCD4" }}>space</span>
            </Typography>
          </Box>
          <Typography sx={{ mt: 1.5, color: "#8B949E", fontSize: "0.78rem", fontFamily: '"IBM Plex Mono"' }}>
            управление ресурсами рабочей области
          </Typography>
        </Box>
        <Card>
          <Tabs value={tab} onChange={(_, v) => setTab(v)}
            sx={{ borderBottom: "1px solid #30363D",
              "& .MuiTab-root": { fontFamily: '"IBM Plex Mono",monospace', fontSize: "0.78rem", color: "#8B949E" },
              "& .Mui-selected": { color: "#00BCD4 !important" },
              "& .MuiTabs-indicator": { backgroundColor: "#00BCD4" } }}>
            <Tab icon={<Login sx={{ fontSize: 15 }} />} iconPosition="start" label="Войти" />
            <Tab icon={<PersonAdd sx={{ fontSize: 15 }} />} iconPosition="start" label="Регистрация" />
          </Tabs>
          <CardContent sx={{ p: 3 }}>
            {tab === 0 ? (
              <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
                <TextField size="small" label="Username" value={lf.username}
                  onChange={e => setLf(f => ({ ...f, username: e.target.value }))}
                  onKeyDown={e => e.key === "Enter" && doLogin()}
                  InputProps={{ startAdornment: <InputAdornment position="start"><Person sx={{ fontSize: 15, color: "#8B949E" }} /></InputAdornment> }} />
                <TextField size="small" label="Password" type={show ? "text" : "password"} value={lf.password}
                  onChange={e => setLf(f => ({ ...f, password: e.target.value }))}
                  onKeyDown={e => e.key === "Enter" && doLogin()}
                  InputProps={{
                    startAdornment: <InputAdornment position="start"><Lock sx={{ fontSize: 15, color: "#8B949E" }} /></InputAdornment>,
                    endAdornment: <InputAdornment position="end"><IconButton size="small" onClick={() => setShow(p => !p)}>{show ? <VisibilityOff sx={{ fontSize: 15 }} /> : <Visibility sx={{ fontSize: 15 }} />}</IconButton></InputAdornment>,
                  }} />
                <Button variant="contained" onClick={doLogin} disabled={busy}
                  startIcon={busy ? <CircularProgress size={13} color="inherit" /> : <Login sx={{ fontSize: 15 }} />}>
                  {busy ? "Входим..." : "Войти"}
                </Button>
              </Box>
            ) : (
              <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
                {[["Username","username",Person],["Full Name","full_name",Business],["Email","email",Email]].map(([label, key, Icon]) => (
                  <TextField key={key} size="small" label={label} value={rf[key]}
                    error={!!rfErr[key]} helperText={rfErr[key] || ""}
                    onChange={e => { setRf(f => ({ ...f, [key]: e.target.value })); setRfErr(p => ({ ...p, [key]: "" })); }}
                    InputProps={{ startAdornment: <InputAdornment position="start"><Icon sx={{ fontSize: 15, color: "#8B949E" }} /></InputAdornment> }} />
                ))}
                <TextField size="small" label="Password" type={show ? "text" : "password"} value={rf.password}
                  error={!!rfErr.password} helperText={rfErr.password || "Минимум 8 символов"}
                  onChange={e => { setRf(f => ({ ...f, password: e.target.value })); setRfErr(p => ({ ...p, password: "" })); }}
                  InputProps={{
                    startAdornment: <InputAdornment position="start"><Lock sx={{ fontSize: 15, color: "#8B949E" }} /></InputAdornment>,
                    endAdornment: <InputAdornment position="end"><IconButton size="small" onClick={() => setShow(p => !p)}>{show ? <VisibilityOff sx={{ fontSize: 15 }} /> : <Visibility sx={{ fontSize: 15 }} />}</IconButton></InputAdornment>,
                  }} />
                <Button variant="contained" onClick={doReg} disabled={busy}
                  startIcon={busy ? <CircularProgress size={13} color="inherit" /> : <PersonAdd sx={{ fontSize: 15 }} />}>
                  {busy ? "Создаём..." : "Создать аккаунт"}
                </Button>
              </Box>
            )}
          </CardContent>
        </Card>
      </Box>
    </Box>
  );
}

function MiniDialog({ open, onClose, title, Icon, children, actions }) {
  return (
    <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth
      PaperProps={{ sx: { border: "1px solid #30363D", background: "#161B22" } }}>
      <DialogTitle sx={{ fontFamily: '"IBM Plex Sans"', fontSize: "0.95rem", borderBottom: "1px solid #30363D", pb: 1.5 }}>
        {Icon && <Icon sx={{ fontSize: 16, mr: 1, color: "#00BCD4", verticalAlign: "middle" }} />}{title}
      </DialogTitle>
      <DialogContent sx={{ pt: "18px !important" }}>{children}</DialogContent>
      <DialogActions sx={{ borderTop: "1px solid #30363D", p: 1.5, gap: 1 }}>{actions}</DialogActions>
    </Dialog>
  );
}

function CreateWsDialog({ open, onClose, onCreated }) {
  const { token } = useAuth(); const notify = useSnack();
  const [name, setName] = useState(""); const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (!name.trim()) return; setBusy(true);
    try { const ws = await api.createWs({ name }, token); notify(`Workspace "${ws.name}" создан`); onCreated(ws); onClose(); setName(""); }
    catch (e) { notify(e.message, "error"); } finally { setBusy(false); }
  };
  return (
    <MiniDialog open={open} onClose={onClose} title="Новый workspace" Icon={WorkspacePremium}
      actions={[<Button size="small" onClick={onClose}>Отмена</Button>,
        <Button size="small" variant="contained" onClick={submit} disabled={busy}>{busy ? <CircularProgress size={13} color="inherit" /> : "Создать"}</Button>]}>
      <TextField fullWidth size="small" label="Название" value={name} onChange={e => setName(e.target.value)} onKeyDown={e => e.key === "Enter" && submit()} autoFocus />
    </MiniDialog>
  );
}

function JoinWsDialog({ open, onClose, onJoined }) {
  const { token } = useAuth(); const notify = useSnack();
  const [code, setCode] = useState(""); const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (!code.trim()) return; setBusy(true);
    try { const res = await api.joinWs({ invite_code: code }, token); notify(`Вступили в "${res.workspace_name}"`); onJoined(res); onClose(); setCode(""); }
    catch (e) { notify(e.message, "error"); } finally { setBusy(false); }
  };
  return (
    <MiniDialog open={open} onClose={onClose} title="Войти по коду" Icon={Group}
      actions={[<Button size="small" onClick={onClose}>Отмена</Button>,
        <Button size="small" variant="contained" onClick={submit} disabled={busy}>{busy ? <CircularProgress size={13} color="inherit" /> : "Войти"}</Button>]}>
      <TextField fullWidth size="small" label="Invite code" value={code}
        onChange={e => setCode(e.target.value.toUpperCase())}
        onKeyDown={e => e.key === "Enter" && submit()} autoFocus
        inputProps={{ style: { letterSpacing: "0.2em" } }} />
    </MiniDialog>
  );
}

function AddResourceDialog({ open, onClose, workspaceId, onAdded }) {
  const { token } = useAuth(); const notify = useSnack();
  const [form, setForm] = useState({ name: "", type: "room" }); const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (!form.name.trim()) return; setBusy(true);
    try { await api.addResource(workspaceId, form, token); notify(`Ресурс "${form.name}" добавлен`); onAdded(); onClose(); setForm({ name: "", type: "room" }); }
    catch (e) { notify(e.message, "error"); } finally { setBusy(false); }
  };
  return (
    <MiniDialog open={open} onClose={onClose} title="Новый ресурс" Icon={Add}
      actions={[<Button size="small" onClick={onClose}>Отмена</Button>,
        <Button size="small" variant="contained" onClick={submit} disabled={busy}>{busy ? <CircularProgress size={13} color="inherit" /> : "Добавить"}</Button>]}>
      <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
        <TextField fullWidth size="small" label="Название" value={form.name}
          onChange={e => setForm(f => ({ ...f, name: e.target.value }))} autoFocus />
        <FormControl fullWidth size="small">
          <InputLabel>Тип</InputLabel>
          <Select value={form.type} label="Тип" onChange={e => setForm(f => ({ ...f, type: e.target.value }))}
            sx={{ fontFamily: '"IBM Plex Mono"', fontSize: "0.85rem" }}>
            {Object.entries(RES_CFG).map(([k, v]) => (
              <MenuItem key={k} value={k} sx={{ fontFamily: '"IBM Plex Mono"', fontSize: "0.85rem" }}>
                <v.Icon sx={{ fontSize: 15, mr: 1, color: v.color }} />{v.label}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
      </Box>
    </MiniDialog>
  );
}

function BookDialog({ open, onClose, resource, workspaceId, onBooked }) {
  const { token, user } = useAuth(); const notify = useSnack();
  const now = new Date();
  const pad = n => String(n).padStart(2, "0");
  const localNow = `${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
  const [form, setForm] = useState({ start_time: localNow, end_time: localNow, title: "", participants: [] });
  const [members, setMembers] = useState([]);
  const [busy, setBusy] = useState(false);
  const isRoom = resource?.type === "room";

  useEffect(() => {
    if (open && workspaceId && isRoom) {
      api.wsMembers(workspaceId, token).then(m => setMembers(m.filter(mb => mb.username !== user?.username))).catch(() => {});
    }
  }, [open, workspaceId, isRoom, token, user]);

  const submit = async () => {
    setBusy(true);
    try {
      await api.book({
        resource_id: resource.resource_id,
        start_time: new Date(form.start_time).toISOString(),
        end_time: new Date(form.end_time).toISOString(),
        title: isRoom ? form.title : undefined,
        participants: isRoom ? form.participants : undefined,
      }, token);
      notify(`Забронировано: ${resource.name}`);
      onBooked(); onClose();
    } catch (e) { notify(e.message, "error"); } finally { setBusy(false); }
  };

  const cfg = resource ? (RES_CFG[resource.type] || RES_CFG.other) : RES_CFG.other;

  return (
    <MiniDialog open={open} onClose={onClose}
      title={<>Бронь — <span style={{ color: cfg.color }}>{resource?.name}</span></>}
      Icon={Schedule}
      actions={[<Button size="small" onClick={onClose}>Отмена</Button>,
        <Button size="small" variant="contained" onClick={submit} disabled={busy}>{busy ? <CircularProgress size={13} color="inherit" /> : "Забронировать"}</Button>]}>
      <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
        <TextField size="small" label="Начало" type="datetime-local" value={form.start_time}
          onChange={e => setForm(f => ({ ...f, start_time: e.target.value }))} InputLabelProps={{ shrink: true }} />
        <TextField size="small" label="Конец" type="datetime-local" value={form.end_time}
          onChange={e => setForm(f => ({ ...f, end_time: e.target.value }))} InputLabelProps={{ shrink: true }} />
        {isRoom && (
          <>
            <TextField size="small" label="Тема встречи" value={form.title}
              onChange={e => setForm(f => ({ ...f, title: e.target.value }))} required />
            <Autocomplete multiple size="small"
              options={members.map(m => m.username)}
              value={form.participants}
              onChange={(_, v) => setForm(f => ({ ...f, participants: v }))}
              renderInput={params => <TextField {...params} label="Участники" placeholder="username..." />}
              renderTags={(val, getTagProps) => val.map((opt, i) => (
                <Chip label={opt} size="small" {...getTagProps({ index: i })}
                  sx={{ fontFamily: '"IBM Plex Mono"', fontSize: "0.72rem", background: "#00BCD422", color: "#00BCD4" }} />
              ))} />
          </>
        )}
      </Box>
    </MiniDialog>
  );
}

const MONTHS_RU = ["Январь","Февраль","Март","Апрель","Май","Июнь","Июль","Август","Сентябрь","Октябрь","Ноябрь","Декабрь"];
const DAYS_RU   = ["Пн","Вт","Ср","Чт","Пт","Сб","Вс"];

function CalendarView({ resources }) {
  const today = new Date();
  const [cur, setCur] = useState({ year: today.getFullYear(), month: today.getMonth() });
  const [selected, setSelected] = useState(null);

  const byDate = {};
  for (const r of resources) {
    const cfg = RES_CFG[r.type] || RES_CFG.other;
    for (const b of r.bookings) {
      const d = new Date(b.start_time);
      const key = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
      if (!byDate[key]) byDate[key] = [];
      byDate[key].push({ ...b, resource_name: r.name, resource_type: r.type, color: cfg.color });
    }
  }

  const firstDay = new Date(cur.year, cur.month, 1);
  let startOffset = firstDay.getDay() - 1;
  if (startOffset < 0) startOffset = 6;
  const daysInMonth = new Date(cur.year, cur.month + 1, 0).getDate();
  const cells = [];
  for (let i = 0; i < startOffset; i++) cells.push(null);
  for (let d = 1; d <= daysInMonth; d++) cells.push(d);

  const prev = () => setCur(c => c.month === 0 ? { year: c.year - 1, month: 11 } : { year: c.year, month: c.month - 1 });
  const next = () => setCur(c => c.month === 11 ? { year: c.year + 1, month: 0  } : { year: c.year, month: c.month + 1 });

  const fmt = (iso) => new Date(iso).toLocaleTimeString("ru", { hour: "2-digit", minute: "2-digit" });

  return (
    <Box>
      {/* Header */}
      <Box sx={{ display: "flex", alignItems: "center", justifyContent: "space-between", mb: 2 }}>
        <Typography sx={{ fontFamily: '"IBM Plex Sans"', fontWeight: 600, fontSize: "1rem" }}>
          {MONTHS_RU[cur.month]} {cur.year}
        </Typography>
        <Box sx={{ display: "flex", gap: 0.5 }}>
          <IconButton size="small" onClick={prev} sx={{ color: "#8B949E" }}><ChevronLeft sx={{ fontSize: 18 }} /></IconButton>
          <Button size="small" onClick={() => setCur({ year: today.getFullYear(), month: today.getMonth() })}
            sx={{ color: "#8B949E", fontSize: "0.72rem", fontFamily: '"IBM Plex Mono"', minWidth: 0, px: 1 }}>
            Сегодня
          </Button>
          <IconButton size="small" onClick={next} sx={{ color: "#8B949E" }}><ChevronRight sx={{ fontSize: 18 }} /></IconButton>
        </Box>
      </Box>

      {/* Day headers */}
      <Box sx={{ display: "grid", gridTemplateColumns: "repeat(7,1fr)", mb: 0.5 }}>
        {DAYS_RU.map(d => (
          <Box key={d} sx={{ textAlign: "center", py: 0.5 }}>
            <Typography sx={{ fontSize: "0.68rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"', letterSpacing: "0.05em" }}>{d}</Typography>
          </Box>
        ))}
      </Box>

      {/* Grid */}
      <Box sx={{ display: "grid", gridTemplateColumns: "repeat(7,1fr)", gap: "2px" }}>
        {cells.map((day, i) => {
          if (!day) return <Box key={`e${i}`} sx={{ minHeight: 72, background: "#0D1117", borderRadius: 1 }} />;
          const key = `${cur.year}-${cur.month}-${day}`;
          const dayBookings = byDate[key] || [];
          const isToday = today.getFullYear() === cur.year && today.getMonth() === cur.month && today.getDate() === day;
          const hasSel = selected?.key === key;
          return (
            <Box key={key} onClick={() => setSelected(dayBookings.length > 0 || isToday ? (hasSel ? null : { key, day, bookings: dayBookings }) : null)}
              sx={{
                minHeight: 72, p: 0.5, borderRadius: 1, cursor: dayBookings.length > 0 ? "pointer" : "default",
                background: hasSel ? "#21262D" : "#161B22",
                border: isToday ? "1px solid #00BCD4" : "1px solid #21262D",
                "&:hover": dayBookings.length > 0 ? { borderColor: "#484F58" } : {},
                transition: "border-color 0.15s",
              }}>
              <Typography sx={{
                fontSize: "0.75rem", fontFamily: '"IBM Plex Mono"', lineHeight: 1,
                color: isToday ? "#00BCD4" : "#8B949E",
                fontWeight: isToday ? 700 : 400,
              }}>{day}</Typography>
              <Box sx={{ mt: 0.5, display: "flex", flexDirection: "column", gap: "2px" }}>
                {dayBookings.slice(0, 3).map((b, bi) => (
                  <Box key={bi} sx={{
                    background: `${b.color}33`, border: `1px solid ${b.color}55`,
                    borderRadius: "3px", px: 0.5, overflow: "hidden",
                  }}>
                    <Typography sx={{ fontSize: "0.6rem", color: b.color, fontFamily: '"IBM Plex Mono"', whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                      {fmt(b.start_time)} {b.resource_name}
                    </Typography>
                  </Box>
                ))}
                {dayBookings.length > 3 && (
                  <Typography sx={{ fontSize: "0.6rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"' }}>+{dayBookings.length - 3}</Typography>
                )}
              </Box>
            </Box>
          );
        })}
      </Box>

      {/* Day detail panel */}
      {selected && (
        <Box sx={{ mt: 2, border: "1px solid #30363D", borderRadius: 1, p: 2, background: "#161B22" }}>
          <Typography sx={{ fontSize: "0.8rem", fontFamily: '"IBM Plex Sans"', fontWeight: 600, mb: 1.5, color: "#E6EDF3" }}>
            {selected.day} {MONTHS_RU[cur.month]}
          </Typography>
          {selected.bookings.length === 0 ? (
            <Typography sx={{ fontSize: "0.78rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"' }}>Нет броней</Typography>
          ) : (
            selected.bookings.map((b, i) => (
              <Box key={i} sx={{ display: "flex", gap: 2, py: 1, borderTop: i > 0 ? "1px solid #21262D" : "none", alignItems: "flex-start" }}>
                <Box sx={{ width: 3, borderRadius: 1, background: b.color, alignSelf: "stretch", flexShrink: 0 }} />
                <Box sx={{ flex: 1 }}>
                  <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <Typography sx={{ fontSize: "0.82rem", fontFamily: '"IBM Plex Sans"', fontWeight: 600 }}>
                      {b.resource_name}
                      {b.title && <span style={{ color: "#8B949E", fontWeight: 400, marginLeft: 8, fontSize: "0.78rem" }}>{b.title}</span>}
                    </Typography>
                    <Typography sx={{ fontSize: "0.72rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"' }}>
                      {fmt(b.start_time)} — {fmt(b.end_time)}
                    </Typography>
                  </Box>
                  <Typography sx={{ fontSize: "0.72rem", color: "#8B949E", mt: 0.25 }}>
                    {b.username}
                    {b.participants?.length > 0 && ` · участники: ${b.participants.join(", ")}`}
                  </Typography>
                </Box>
              </Box>
            ))
          )}
        </Box>
      )}
    </Box>
  );
}

function ResourceCard({ resource, workspaceId, onBook, onRefresh }) {
  const [exp, setExp] = useState(false);
  const cfg = RES_CFG[resource.type] || RES_CFG.other;
  const fmt = iso => new Date(iso).toLocaleString("ru", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

  return (
    <Card sx={{ position: "relative", overflow: "hidden" }}>
      <Box sx={{ position: "absolute", top: 0, left: 0, width: 3, height: "100%", background: cfg.color }} />
      <CardContent sx={{ pl: 2.5 }}>
        <Box sx={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
          <Box>
            <Box sx={{ display: "flex", alignItems: "center", gap: 0.75, mb: 0.5 }}>
              <cfg.Icon sx={{ fontSize: 15, color: cfg.color }} />
              <Typography sx={{ fontFamily: '"IBM Plex Sans"', fontWeight: 600, fontSize: "0.9rem" }}>{resource.name}</Typography>
            </Box>
            <Box sx={{ display: "flex", gap: 0.75 }}>
              <Chip label={cfg.label} size="small"
                sx={{ background: `${cfg.color}22`, color: cfg.color, border: `1px solid ${cfg.color}44`, fontSize: "0.68rem" }} />
              {resource.bookings.length > 0 && (
                <Chip label={`${resource.bookings.length} бронь`} size="small"
                  sx={{ background: "#FF990022", color: "#FF9900", border: "1px solid #FF990044", fontSize: "0.68rem" }} />
              )}
            </Box>
          </Box>
          <Button size="small" variant="outlined" onClick={() => onBook(resource)}
            sx={{ borderColor: "#30363D", color: "#8B949E", fontSize: "0.7rem",
              "&:hover": { borderColor: cfg.color, color: cfg.color } }}>
            Бронь
          </Button>
        </Box>

        {resource.bookings.length > 0 && (
          <>
            <Button size="small" onClick={() => setExp(e => !e)}
              sx={{ mt: 0.75, p: 0, color: "#8B949E", fontSize: "0.7rem", fontFamily: '"IBM Plex Mono"', "&:hover": { color: "#00BCD4" } }}>
              {exp ? "Скрыть" : `${resource.bookings.length} бронирований`}
              <KeyboardArrowRight sx={{ fontSize: 13, transform: exp ? "rotate(90deg)" : "none", transition: "transform 0.2s" }} />
            </Button>
            {exp && resource.bookings.map(b => (
              <Box key={b.id} sx={{ mt: 0.5, pt: 0.75, borderTop: "1px solid #21262D" }}>
                <Box sx={{ display: "flex", justifyContent: "space-between" }}>
                  <Typography sx={{ fontSize: "0.75rem", fontFamily: '"IBM Plex Mono"', color: "#E6EDF3" }}>
                    {b.username}{b.title && ` · ${b.title}`}
                  </Typography>
                  <Typography sx={{ fontSize: "0.7rem", color: "#8B949E" }}>
                    {fmt(b.start_time)} → {new Date(b.end_time).toLocaleTimeString("ru", { hour: "2-digit", minute: "2-digit" })}
                  </Typography>
                </Box>
                {b.participants?.length > 0 && (
                  <Typography sx={{ fontSize: "0.68rem", color: "#8B949E", mt: 0.25 }}>
                    участники: {b.participants.join(", ")}
                  </Typography>
                )}
              </Box>
            ))}
          </>
        )}
      </CardContent>
    </Card>
  );
}

function MyBookingsTab() {
  const { token } = useAuth();
  const notify = useSnack();
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading]   = useState(true);
  const [selected, setSelected] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    try { setBookings(await api.myBookings(token)); }
    catch (e) { notify(e.message, "error"); }
    finally { setLoading(false); }
  }, [token]);

  useEffect(() => { load(); }, [load]);

  const fmt = iso => new Date(iso).toLocaleString("ru", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const upcoming = bookings.filter(b => new Date(b.end_time) > new Date());
  const past     = bookings.filter(b => new Date(b.end_time) <= new Date());

  const BookingRow = ({ b }) => {
    const cfg = RES_CFG[b.resource_type] || RES_CFG.other;
    const isSel = selected?.id === b.id;
    return (
      <Box onClick={() => setSelected(isSel ? null : b)} sx={{
        p: 1.5, borderRadius: 1, cursor: "pointer", mb: 0.5,
        background: isSel ? "#21262D" : "#161B22",
        border: `1px solid ${isSel ? "#484F58" : "#30363D"}`,
        "&:hover": { borderColor: "#484F58" }, transition: "all 0.15s",
      }}>
        <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <Box sx={{ display: "flex", gap: 1, alignItems: "center" }}>
            <cfg.Icon sx={{ fontSize: 15, color: cfg.color }} />
            <Box>
              <Typography sx={{ fontSize: "0.85rem", fontFamily: '"IBM Plex Sans"', fontWeight: 600 }}>
                {b.resource_name}
                {b.title && <span style={{ color: "#8B949E", fontWeight: 400, marginLeft: 6, fontSize: "0.78rem" }}>· {b.title}</span>}
              </Typography>
              <Typography sx={{ fontSize: "0.7rem", color: "#8B949E" }}>{b.workspace_name}</Typography>
            </Box>
          </Box>
          <Box sx={{ textAlign: "right" }}>
            <Typography sx={{ fontSize: "0.72rem", fontFamily: '"IBM Plex Mono"', color: "#E6EDF3" }}>
              {fmt(b.start_time)}
            </Typography>
            <Typography sx={{ fontSize: "0.68rem", color: "#8B949E" }}>
              → {new Date(b.end_time).toLocaleTimeString("ru", { hour: "2-digit", minute: "2-digit" })}
            </Typography>
          </Box>
        </Box>

        {isSel && (
          <Box sx={{ mt: 1.5, pt: 1.5, borderTop: "1px solid #30363D", display: "flex", flexDirection: "column", gap: 0.75 }}>
            <Row label="Тип" value={cfg.label} color={cfg.color} />
            <Row label="Роль" value={b.is_organizer ? "Организатор" : "Участник"}
              color={b.is_organizer ? "#00BCD4" : "#FF9800"} />
            {b.title       && <Row label="Тема"       value={b.title} />}
            {b.participants?.length > 0 && <Row label="Участники" value={b.participants.join(", ")} />}
          </Box>
        )}
      </Box>
    );
  };

  if (loading) return <LinearProgress sx={{ mt: 2 }} />;

  return (
    <Box>
      <Box sx={{ display: "flex", justifyContent: "flex-end", mb: 2 }}>
        <IconButton size="small" onClick={load} sx={{ color: "#8B949E" }}><Refresh sx={{ fontSize: 16 }} /></IconButton>
      </Box>
      {bookings.length === 0 ? (
        <Box sx={{ textAlign: "center", py: 6, color: "#8B949E", border: "1px dashed #30363D", borderRadius: 1 }}>
          <BookOnline sx={{ fontSize: 36, mb: 1, opacity: 0.4 }} />
          <Typography sx={{ fontSize: "0.85rem", fontFamily: '"IBM Plex Mono"' }}>Нет броней</Typography>
        </Box>
      ) : (
        <>
          {upcoming.length > 0 && (
            <>
              <SectionLabel>Предстоящие · {upcoming.length}</SectionLabel>
              {upcoming.map(b => <BookingRow key={b.id} b={b} />)}
            </>
          )}
          {past.length > 0 && (
            <>
              <SectionLabel sx={{ mt: 2 }}>Прошедшие · {past.length}</SectionLabel>
              {past.map(b => <BookingRow key={b.id} b={b} />)}
            </>
          )}
        </>
      )}
    </Box>
  );
}

function Row({ label, value, color }) {
  return (
    <Box sx={{ display: "flex", gap: 1 }}>
      <Typography sx={{ fontSize: "0.7rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"', minWidth: 80 }}>{label}</Typography>
      <Typography sx={{ fontSize: "0.7rem", color: color || "#E6EDF3", fontFamily: '"IBM Plex Mono"' }}>{value}</Typography>
    </Box>
  );
}
function SectionLabel({ children, sx: sxProp = {} }) {
  return (
    <Typography sx={{ fontSize: "0.65rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"',
      letterSpacing: "0.08em", textTransform: "uppercase", mb: 1, ...sxProp }}>
      {children}
    </Typography>
  );
}

function ProfileTab() {
  const { user, token, refreshUser } = useAuth();
  const notify = useSnack();
  const [edit, setEdit] = useState(false);
  const [form, setForm] = useState({});
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setForm({
      full_name:  user?.full_name  || "",
      department: user?.department || "",
      position:   user?.position   || "",
      interests:  user?.interests  || "",
    });
  }, [user]);

  const save = async () => {
    setBusy(true);
    try {
      await api.updateMe(form, token);
      await refreshUser();
      notify("Профиль обновлён");
      setEdit(false);
    } catch (e) { notify(e.message, "error"); }
    finally { setBusy(false); }
  };

  const fields = [
    { key: "full_name", label: "Полное имя", Icon: Person },
    { key: "department", label: "Отдел", Icon: Business },
    { key: "position", label: "Должность", Icon: WorkspacePremium },
    { key: "interests", label: "Интересы", Icon: Schedule, multiline: true },
  ];

  return (
    <Box sx={{ maxWidth: 480 }}>
      <Box sx={{ display: "flex", alignItems: "center", justifyContent: "space-between", mb: 2.5 }}>
        <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
          <Avatar sx={{ width: 44, height: 44, background: "#00BCD422", color: "#00BCD4", border: "1px solid #00BCD444", fontSize: "1.1rem" }}>
            {user?.username?.[0]?.toUpperCase()}
          </Avatar>
          <Box>
            <Typography sx={{ fontFamily: '"IBM Plex Sans"', fontWeight: 600 }}>{user?.username}</Typography>
            <Typography sx={{ fontSize: "0.75rem", color: "#8B949E" }}>{user?.email}</Typography>
          </Box>
        </Box>
        {!edit ? (
          <Button size="small" startIcon={<Edit sx={{ fontSize: 14 }} />} onClick={() => setEdit(true)}
            sx={{ borderColor: "#30363D", color: "#8B949E", border: "1px solid", fontSize: "0.72rem",
              "&:hover": { borderColor: "#00BCD4", color: "#00BCD4" } }}>
            Изменить
          </Button>
        ) : (
          <Box sx={{ display: "flex", gap: 1 }}>
            <Button size="small" startIcon={<Cancel sx={{ fontSize: 14 }} />} onClick={() => setEdit(false)}
              sx={{ color: "#8B949E", fontSize: "0.72rem" }}>Отмена</Button>
            <Button size="small" variant="contained" startIcon={busy ? <CircularProgress size={12} color="inherit" /> : <Save sx={{ fontSize: 14 }} />}
              onClick={save} disabled={busy} sx={{ fontSize: "0.72rem" }}>Сохранить</Button>
          </Box>
        )}
      </Box>

      <Divider sx={{ borderColor: "#30363D", mb: 2.5 }} />

      <Box sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
        {fields.map(({ key, label, Icon, multiline }) => (
          edit ? (
            <TextField key={key} size="small" label={label} value={form[key]}
              onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
              multiline={multiline} rows={multiline ? 2 : 1}
              InputProps={{ startAdornment: <InputAdornment position="start"><Icon sx={{ fontSize: 15, color: "#8B949E" }} /></InputAdornment> }} />
          ) : (
            <Box key={key} sx={{ display: "flex", gap: 1.5, alignItems: "flex-start" }}>
              <Icon sx={{ fontSize: 15, color: "#8B949E", mt: "3px", flexShrink: 0 }} />
              <Box>
                <Typography sx={{ fontSize: "0.65rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"', letterSpacing: "0.06em", textTransform: "uppercase" }}>{label}</Typography>
                <Typography sx={{ fontSize: "0.82rem", color: user?.[key] ? "#E6EDF3" : "#484F58", fontFamily: '"IBM Plex Mono"' }}>
                  {user?.[key] || "—"}
                </Typography>
              </Box>
            </Box>
          )
        ))}
      </Box>
    </Box>
  );
}


function MembersTab({ workspaceId }) {
  const { token, user } = useAuth();
  const notify = useSnack();
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [myRole,  setMyRole]  = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const m = await api.wsMembers(workspaceId, token);
      setMembers(m);
      const me = m.find(mb => mb.username === user?.username);
      setMyRole(me?.role);
    } catch (e) { notify(e.message, "error"); }
    finally { setLoading(false); }
  }, [workspaceId, token, user]);

  useEffect(() => { load(); }, [load]);

  const kick = async (username) => {
    try {
      await api.kickMember(workspaceId, username, token);
      notify(`${username} удалён`);
      load();
    } catch (e) { notify(e.message, "error"); }
  };

  const ROLE_COLORS = { owner: "#00BCD4", admin: "#FF9800", employee: "#8B949E" };
  const canKick = myRole === "owner" || myRole === "admin";

  if (loading) return <LinearProgress sx={{ mt: 2 }} />;

  return (
    <Box>
      <Box sx={{ display: "flex", justifyContent: "flex-end", mb: 1.5 }}>
        <IconButton size="small" onClick={load} sx={{ color: "#8B949E" }}><Refresh sx={{ fontSize: 16 }} /></IconButton>
      </Box>
      {members.map(m => (
        <Box key={m.username} sx={{
          display: "flex", alignItems: "center", justifyContent: "space-between",
          px: 1.5, py: 1, mb: 0.5, borderRadius: 1,
          background: "#161B22", border: "1px solid #30363D",
        }}>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
            <Avatar sx={{ width: 28, height: 28, fontSize: "0.72rem",
              background: `${ROLE_COLORS[m.role]}22`, color: ROLE_COLORS[m.role],
              border: `1px solid ${ROLE_COLORS[m.role]}44` }}>
              {m.username[0].toUpperCase()}
            </Avatar>
            <Box>
              <Typography sx={{ fontSize: "0.82rem", fontFamily: '"IBM Plex Mono"' }}>
                {m.username}
                {m.username === user?.username && (
                  <span style={{ color: "#8B949E", fontSize: "0.68rem", marginLeft: 6 }}>· вы</span>
                )}
              </Typography>
              <Typography sx={{ fontSize: "0.68rem", color: "#8B949E" }}>{m.email}</Typography>
            </Box>
          </Box>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
            <Chip label={m.role} size="small"
              sx={{ fontSize: "0.65rem", fontFamily: '"IBM Plex Mono"',
                background: `${ROLE_COLORS[m.role]}22`, color: ROLE_COLORS[m.role],
                border: `1px solid ${ROLE_COLORS[m.role]}44` }} />
            {canKick && m.username !== user?.username && m.role !== "owner" && (
              <Tooltip title="Удалить из workspace">
                <IconButton size="small" onClick={() => kick(m.username)}
                  sx={{ color: "#8B949E", "&:hover": { color: "#f44336" } }}>
                  <Cancel sx={{ fontSize: 14 }} />
                </IconButton>
              </Tooltip>
            )}
          </Box>
        </Box>
      ))}
    </Box>
  );
}

function WorkspacePanel({ workspace }) {
  const { token } = useAuth();
  const notify    = useSnack();
  const [resources, setResources] = useState([]);
  const [loading, setLoading]     = useState(false);
  const [mainTab, setMainTab]     = useState(0); 
  const [addOpen, setAddOpen]     = useState(false);
  const [bookTarget, setBookTarget] = useState(null);
  const [copied, setCopied]       = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try { setResources(await api.wsStatus(workspace.id, token)); }
    catch (e) { notify(e.message, "error"); }
    finally { setLoading(false); }
  }, [workspace.id, token]);

  useEffect(() => { load(); }, [load]);

  const copyCode = () => { navigator.clipboard.writeText(workspace.invite_code); setCopied(true); setTimeout(() => setCopied(false), 2000); };

  return (
    <Box>
      {/* Workspace header */}
      <Box sx={{ display: "flex", alignItems: "center", justifyContent: "space-between", mb: 2, pb: 2, borderBottom: "1px solid #30363D" }}>
        <Box>
          <Typography sx={{ fontFamily: '"IBM Plex Sans"', fontWeight: 600, fontSize: "1rem" }}>{workspace.name}</Typography>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1, mt: 0.5 }}>
            <Typography sx={{ fontSize: "0.68rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"' }}>invite:</Typography>
            <Chip label={workspace.invite_code === "—" ? "—" : workspace.invite_code} size="small"
              onClick={workspace.invite_code !== "—" ? copyCode : undefined}
              icon={copied ? <CheckCircle sx={{ fontSize: "11px !important", color: "#4CAF50 !important" }} /> : <ContentCopy sx={{ fontSize: "11px !important" }} />}
              sx={{ fontFamily: '"IBM Plex Mono"', fontSize: "0.75rem", letterSpacing: "0.15em",
                background: "#21262D", border: "1px solid #30363D", cursor: "pointer", "&:hover": { borderColor: "#00BCD4" } }} />
          </Box>
        </Box>
        <Box sx={{ display: "flex", gap: 1 }}>
          <Tooltip title="Обновить">
            <IconButton size="small" onClick={load} sx={{ color: "#8B949E" }}><Refresh sx={{ fontSize: 16 }} /></IconButton>
          </Tooltip>
          <Button size="small" variant="outlined" startIcon={<Add sx={{ fontSize: 13 }} />} onClick={() => setAddOpen(true)}
            sx={{ borderColor: "#30363D", color: "#8B949E", fontSize: "0.7rem", "&:hover": { borderColor: "#00BCD4", color: "#00BCD4" } }}>
            Ресурс
          </Button>
        </Box>
      </Box>

      {/* Sub-tabs */}
      <Tabs value={mainTab} onChange={(_, v) => setMainTab(v)} sx={{
        mb: 2, minHeight: 32,
        "& .MuiTab-root": { fontFamily: '"IBM Plex Mono",monospace', fontSize: "0.75rem", color: "#8B949E", minHeight: 32, py: 0 },
        "& .Mui-selected": { color: "#00BCD4 !important" },
        "& .MuiTabs-indicator": { backgroundColor: "#00BCD4" },
      }}>
        <Tab label="Ресурсы" />
        <Tab label="Календарь" />
        <Tab label="Участники" />
      </Tabs>

      {loading && <LinearProgress sx={{ mb: 2, borderRadius: 1 }} />}

      {mainTab === 0 && (
        resources.length === 0 && !loading ? (
          <Box sx={{ textAlign: "center", py: 6, color: "#8B949E", border: "1px dashed #30363D", borderRadius: 1 }}>
            <Business sx={{ fontSize: 34, mb: 1, opacity: 0.4 }} />
            <Typography sx={{ fontSize: "0.82rem", fontFamily: '"IBM Plex Mono"' }}>Нет ресурсов — добавьте первый</Typography>
          </Box>
        ) : (
          <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fill,minmax(280px,1fr))", gap: 1.5 }}>
            {resources.map(r => (
              <ResourceCard key={r.resource_id} resource={r} workspaceId={workspace.id} onBook={setBookTarget} onRefresh={load} />
            ))}
          </Box>
        )
      )}

      {mainTab === 1 && <CalendarView resources={resources} />}
      {mainTab === 2 && <MembersTab workspaceId={workspace.id} />}

      <AddResourceDialog open={addOpen} onClose={() => setAddOpen(false)} workspaceId={workspace.id} onAdded={load} />
      {bookTarget && (
        <BookDialog open={!!bookTarget} onClose={() => setBookTarget(null)}
          resource={bookTarget} workspaceId={workspace.id}
          onBooked={() => { load(); setBookTarget(null); }} />
      )}
    </Box>
  );
}

function AppDashboard() {
  const { user, logout } = useAuth();
  const notify = useSnack();
  const [workspaces, setWorkspaces] = useState(() => { try { return JSON.parse(localStorage.getItem("workspaces") || "[]"); } catch { return []; } });
  const [activeWs,   setActiveWs]   = useState(null);
  const [globalTab,  setGlobalTab]  = useState(0);
  const [createOpen, setCreateOpen] = useState(false);
  const [joinOpen,   setJoinOpen]   = useState(false);
  const [manualId,   setManualId]   = useState("");

  useEffect(() => {
    localStorage.setItem("workspaces", JSON.stringify(workspaces));
  }, [workspaces]);

  useEffect(() => {
    if (workspaces.length > 0 && !activeWs) setActiveWs(workspaces[0]);
  }, []);

  const onCreated = ws => { const u = [...workspaces, ws]; setWorkspaces(u); setActiveWs(ws); };
  const onJoined  = res => {
    const ws = { id: res.workspace_id, name: res.workspace_name, invite_code: "—" };
    const u = [...workspaces, ws];
    setWorkspaces(u); setActiveWs(ws); setGlobalTab(0);
  };
  const addManual = () => {
    if (!manualId.trim()) return;
    const ws = { id: manualId.trim(), name: `WS ${manualId.slice(0, 8)}`, invite_code: "—" };
    const u = [...workspaces, ws]; setWorkspaces(u); setActiveWs(ws); setManualId("");
  };
  const removeWs = id => {
    const u = workspaces.filter(w => w.id !== id); setWorkspaces(u);
    if (activeWs?.id === id) setActiveWs(u[0] || null);
  };

  return (
    <Box sx={{ display: "flex", minHeight: "100vh", background: "#0D1117" }}>
      {/* Sidebar */}
      <Box sx={{ width: 210, flexShrink: 0, borderRight: "1px solid #30363D", display: "flex", flexDirection: "column" }}>
        {/* Logo */}
        <Box sx={{ px: 2, py: 1.75, borderBottom: "1px solid #30363D", display: "flex", alignItems: "center", gap: 1 }}>
          <CalendarMonth sx={{ color: "#00BCD4", fontSize: 18 }} />
          <Typography sx={{ fontFamily: '"IBM Plex Sans"', fontWeight: 700, fontSize: "0.9rem" }}>
            book<span style={{ color: "#00BCD4" }}>space</span>
          </Typography>
        </Box>

        {/* User pill */}
        <Box sx={{ px: 1.5, py: 1.25, borderBottom: "1px solid #30363D" }}>
          <Box onClick={() => setGlobalTab(2)} sx={{
            display: "flex", alignItems: "center", gap: 1, borderRadius: 1, p: 0.75, cursor: "pointer",
            "&:hover": { background: "#21262D" }, transition: "background 0.15s",
            background: globalTab === 2 ? "#21262D" : "transparent",
          }}>
            <Avatar sx={{ width: 24, height: 24, fontSize: "0.65rem", background: "#00BCD422", color: "#00BCD4", border: "1px solid #00BCD444" }}>
              {user?.username?.[0]?.toUpperCase()}
            </Avatar>
            <Box sx={{ overflow: "hidden" }}>
              <Typography sx={{ fontSize: "0.75rem", fontFamily: '"IBM Plex Mono"', overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {user?.username}
              </Typography>
              {user?.position && (
                <Typography sx={{ fontSize: "0.62rem", color: "#8B949E", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {user.position}
                </Typography>
              )}
            </Box>
          </Box>
        </Box>

        {/* Nav: My bookings */}
        <Box sx={{ px: 1, pt: 1 }}>
          <Box onClick={() => setGlobalTab(1)} sx={{
            display: "flex", alignItems: "center", gap: 1, borderRadius: 1, px: 1.25, py: 0.75, cursor: "pointer",
            background: globalTab === 1 ? "#21262D" : "transparent",
            "&:hover": { background: "#21262D" }, transition: "background 0.15s",
          }}>
            <BookOnline sx={{ fontSize: 14, color: globalTab === 1 ? "#00BCD4" : "#8B949E" }} />
            <Typography sx={{ fontSize: "0.75rem", fontFamily: '"IBM Plex Mono"', color: globalTab === 1 ? "#E6EDF3" : "#8B949E" }}>
              Мои брони
            </Typography>
          </Box>
        </Box>

        {/* Workspaces */}
        <Typography sx={{ px: 2, pt: 1.5, pb: 0.5, fontSize: "0.62rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"', letterSpacing: "0.08em", textTransform: "uppercase" }}>
          Рабочие пространства
        </Typography>
        <Box sx={{ flex: 1, overflow: "auto", px: 1 }}>
          {workspaces.map(ws => (
            <Box key={ws.id} sx={{ display: "flex", alignItems: "center", borderRadius: 1, mb: 0.25,
              background: activeWs?.id === ws.id && globalTab === 0 ? "#21262D" : "transparent",
              border: activeWs?.id === ws.id && globalTab === 0 ? "1px solid #30363D" : "1px solid transparent" }}>
              <Box onClick={() => { setActiveWs(ws); setGlobalTab(0); }} sx={{ flex: 1, display: "flex", alignItems: "center", gap: 0.75, px: 1.25, py: 0.75, cursor: "pointer", minWidth: 0 }}>
                <WorkspacePremium sx={{ fontSize: 13, color: activeWs?.id === ws.id && globalTab === 0 ? "#00BCD4" : "#8B949E", flexShrink: 0 }} />
                <Typography sx={{ fontSize: "0.75rem", fontFamily: '"IBM Plex Mono"', color: activeWs?.id === ws.id && globalTab === 0 ? "#E6EDF3" : "#8B949E",
                  overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {ws.name}
                </Typography>
              </Box>
              <IconButton size="small" onClick={() => removeWs(ws.id)}
                sx={{ color: "#8B949E", opacity: 0.4, "&:hover": { opacity: 1, color: "#f44336" }, mr: 0.25 }}>
                <Cancel sx={{ fontSize: 11 }} />
              </IconButton>
            </Box>
          ))}
        </Box>

        {/* Sidebar actions */}
        <Box sx={{ borderTop: "1px solid #30363D", p: 1.25, display: "flex", flexDirection: "column", gap: 0.75 }}>
          {[
            [<Add sx={{ fontSize: 13 }} />, "Создать", () => setCreateOpen(true)],
            [<Group sx={{ fontSize: 13 }} />, "Войти по коду", () => setJoinOpen(true)],
          ].map(([icon, label, fn], i) => (
            <Button key={i} fullWidth size="small" variant="outlined" startIcon={icon} onClick={fn}
              sx={{ borderColor: "#30363D", color: "#8B949E", fontSize: "0.7rem", justifyContent: "flex-start",
                "&:hover": { borderColor: "#00BCD4", color: "#00BCD4" } }}>
              {label}
            </Button>
          ))}
          <Divider sx={{ borderColor: "#30363D" }} />
          <Button fullWidth size="small" startIcon={<Logout sx={{ fontSize: 13 }} />} onClick={logout}
            sx={{ color: "#8B949E", fontSize: "0.7rem", justifyContent: "flex-start", "&:hover": { color: "#f44336" } }}>
            Выйти
          </Button>
        </Box>
      </Box>

      {/* Main content */}
      <Box sx={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
        {/* Topbar */}
        <Box sx={{ px: 3, py: 1.25, borderBottom: "1px solid #30363D", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <Typography sx={{ fontSize: "0.85rem", fontFamily: '"IBM Plex Sans"', color: "#8B949E" }}>
            {globalTab === 0 && activeWs && <><span>workspace / </span><span style={{ color: "#E6EDF3" }}>{activeWs.name}</span></>}
            {globalTab === 0 && !activeWs && "Выберите workspace"}
            {globalTab === 1 && <span style={{ color: "#E6EDF3" }}>Мои брони</span>}
            {globalTab === 2 && <span style={{ color: "#E6EDF3" }}>Профиль</span>}
          </Typography>
          <Box sx={{ display: "flex", gap: 1 }}>
            <TextField size="small" placeholder="Вставьте ID рабочей области..." value={manualId}
              onChange={e => setManualId(e.target.value)} onKeyDown={e => e.key === "Enter" && addManual()}
              sx={{ width: 200, "& input": { fontSize: "0.72rem", fontFamily: '"IBM Plex Mono"', py: "5px" } }} />
            <Button size="small" variant="outlined" onClick={addManual}
              sx={{ borderColor: "#30363D", color: "#8B949E", fontSize: "0.7rem", "&:hover": { borderColor: "#00BCD4", color: "#00BCD4" } }}>
              + ID
            </Button>
          </Box>
        </Box>

        {/* Content */}
        <Box sx={{ flex: 1, overflow: "auto", p: 3 }}>
          {globalTab === 0 && (
            activeWs ? <WorkspacePanel key={activeWs.id} workspace={activeWs} /> : (
              <Box sx={{ height: "100%", display: "flex", alignItems: "center", justifyContent: "center" }}>
                <Box sx={{ border: "1px dashed #30363D", borderRadius: 2, p: 5, textAlign: "center", maxWidth: 340 }}>
                  <CalendarMonth sx={{ fontSize: 44, color: "#30363D", mb: 2 }} />
                  <Typography sx={{ fontSize: "0.88rem", fontFamily: '"IBM Plex Sans"', fontWeight: 600, mb: 1 }}>
                    Нет активных workspace
                  </Typography>
                  <Typography sx={{ fontSize: "0.75rem", color: "#8B949E", fontFamily: '"IBM Plex Mono"', mb: 3, lineHeight: 1.7 }}>
                    Создайте новый или войдите по invite-коду
                  </Typography>
                  <Box sx={{ display: "flex", gap: 1, justifyContent: "center" }}>
                    <Button size="small" variant="contained" startIcon={<Add sx={{ fontSize: 13 }} />} onClick={() => setCreateOpen(true)}>Создать</Button>
                    <Button size="small" variant="outlined" startIcon={<Group sx={{ fontSize: 13 }} />} onClick={() => setJoinOpen(true)}
                      sx={{ borderColor: "#30363D", color: "#8B949E", "&:hover": { borderColor: "#00BCD4", color: "#00BCD4" } }}>Войти</Button>
                  </Box>
                </Box>
              </Box>
            )
          )}
          {globalTab === 1 && <MyBookingsTab />}
          {globalTab === 2 && <ProfileTab />}
        </Box>
      </Box>

      <CreateWsDialog open={createOpen} onClose={() => setCreateOpen(false)} onCreated={onCreated} />
      <JoinWsDialog   open={joinOpen}   onClose={() => setJoinOpen(false)}   onJoined={onJoined} />
    </Box>
  );
}

export default function App() {
  useEffect(() => {
    const l = document.createElement("link");
    l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;600;700&display=swap";
    document.head.appendChild(l);
  }, []);

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <SnackProvider>
        <AuthProvider>
          <Inner />
        </AuthProvider>
      </SnackProvider>
    </ThemeProvider>
  );
}

function Inner() {
  const { user, loading } = useAuth();
  if (loading) return (
    <Box sx={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#0D1117" }}>
      <CircularProgress size={28} sx={{ color: "#00BCD4" }} />
    </Box>
  );
  return user ? <AppDashboard /> : <AuthPage />;
}