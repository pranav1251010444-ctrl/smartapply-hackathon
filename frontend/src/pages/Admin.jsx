import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { fetchAdminUsers } from "../lib/api";

const date = value => value ? new Date(value).toLocaleString() : "Not recorded";
export default function Admin() {
  const { user, loading } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    if (!user?.is_admin) { setData(null); return; }
    let active = true;
    setBusy(true); setError(""); setData(null);
    fetchAdminUsers(page).then(result => { if (active) setData(result); })
      .catch(err => { if (active) setError(err.message); })
      .finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, [user?.is_admin, page, refresh]);
  if (loading) return <p className="p-8">Loading…</p>;
  if (!user?.is_admin) return <Navigate to="/" replace />;
  return <section className="max-w-7xl mx-auto p-6 space-y-5">
    <div className="flex justify-between items-center gap-4"><div><h1 className="text-3xl font-bold">Account activity</h1><p className="text-gray-500">Private owner dashboard</p></div>
      <button disabled={busy} onClick={() => setRefresh(v => v+1)} className="bg-indigo-600 text-white px-4 py-2 rounded-lg disabled:opacity-50">Refresh</button></div>
    <p>Registered accounts: <strong>{data?.total ?? "—"}</strong></p>
    <p className="text-sm text-gray-500">Login tracking starts with this update; earlier logins cannot be reconstructed. Recent activity means a successful API request, not confirmed online status. Times use your device timezone.</p>
    {error && <p role="alert" className="text-red-600">{error}</p>}
    {busy && <p role="status">Loading accounts…</p>}
    {data && <><div className="overflow-x-auto rounded-xl border dark:border-gray-700"><table className="w-full text-sm text-left"><thead className="bg-gray-100 dark:bg-gray-800"><tr>{["Name", "Email", "Registered", "Last login", "Last activity", "Logins since update"].map(t => <th key={t} className="p-4">{t}</th>)}</tr></thead><tbody>
      {data.users.map(u => <tr key={u.id} className="border-t dark:border-gray-700"><td className="p-4">{u.full_name}</td><td className="p-4">{u.email}</td><td className="p-4">{date(u.created_at)}</td><td className="p-4">{date(u.last_login)}</td><td className="p-4">{date(u.last_seen)}</td><td className="p-4">{u.login_count}</td></tr>)}
    </tbody></table>{!data.users.length && <p className="p-4">No accounts found.</p>}</div>
    <div className="flex gap-4 items-center"><button disabled={page===1} onClick={() => setPage(v=>v-1)} className="disabled:opacity-40">Previous</button><span>Page {page}</span><button disabled={page*50>=data.total} onClick={() => setPage(v=>v+1)} className="disabled:opacity-40">Next</button></div></>}
  </section>;
}
