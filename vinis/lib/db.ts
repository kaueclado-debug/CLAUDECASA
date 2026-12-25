"use client";

import { createStore, del, entries, get, set, setMany, clear, type UseStore } from "idb-keyval";
import { useCallback, useEffect, useState } from "react";
import type { Turntable, VinylRecord } from "./types";

// Cada coleção vive no seu próprio banco IndexedDB, no aparelho.
let recordStore: UseStore | null = null;
let turntableStore: UseStore | null = null;

function records() {
  return (recordStore ??= createStore("vinis-records", "records"));
}
function turntables() {
  return (turntableStore ??= createStore("vinis-turntables", "turntables"));
}

const CHANGE_EVENT = "vinis:change";

/** O que mudou. Sem `put` nem `del`, a tela relê a lista inteira do banco. */
type Change = { store: "records" | "turntables"; put?: VinylRecord[]; del?: string };

function tellScreens(change: Change) {
  window.dispatchEvent(new CustomEvent<Change>(CHANGE_EVENT, { detail: change }));
}

// Outras abas do app: recebem só o aviso e releem do banco. Aba escondida espera voltar à frente.
const otherTabs =
  typeof window !== "undefined" && "BroadcastChannel" in window ? new BroadcastChannel("vinis") : null;
if (otherTabs) {
  const pending = new Set<Change["store"]>();
  const flush = () => {
    if (document.visibilityState !== "visible") return;
    for (const store of pending) tellScreens({ store });
    pending.clear();
  };
  otherTabs.onmessage = (event: MessageEvent<Change["store"]>) => {
    pending.add(event.data);
    flush();
  };
  document.addEventListener("visibilitychange", flush);
}

function notify(change: Change) {
  tellScreens(change);
  otherTabs?.postMessage(change.store);
}

/** Aplica a mudança na lista já carregada. Os outros discos continuam sendo os mesmos objetos. */
function applyChange(list: VinylRecord[], { put = [], del }: Change) {
  const changed = new Map(put.map((r) => [r.id, r]));
  const next = list.filter((r) => r.id !== del).map((r) => changed.get(r.id) ?? r);
  const known = new Set(list.map((r) => r.id));
  const added = put.filter((r) => !known.has(r.id));
  // Mesma ordem do IndexedDB: por id.
  return added.length ? [...next, ...added].sort((a, b) => (a.id < b.id ? -1 : 1)) : next;
}

export function newId() {
  return crypto.randomUUID();
}

export async function listRecords(): Promise<VinylRecord[]> {
  const all = await entries<string, VinylRecord>(records());
  return all.map(([, value]) => value);
}

export async function getRecord(id: string) {
  return get<VinylRecord>(id, records());
}

export async function saveRecord(record: VinylRecord) {
  await set(record.id, record, records());
  notify({ store: "records", put: [record] });
}

export async function updateRecord(id: string, patch: Partial<VinylRecord>) {
  const current = await getRecord(id);
  if (!current) return;
  await saveRecord({ ...current, ...patch });
}

export async function saveRecords(list: VinylRecord[]) {
  await setMany(list.map((r) => [r.id, r]), records());
  notify({ store: "records", put: list });
}

export async function deleteRecord(id: string) {
  await del(id, records());
  notify({ store: "records", del: id });
}

export async function listTurntables(): Promise<Turntable[]> {
  const all = await entries<string, Turntable>(turntables());
  return all.map(([, value]) => value).sort((a, b) => a.addedAt - b.addedAt);
}

export async function saveTurntable(t: Turntable) {
  await set(t.id, t, turntables());
  notify({ store: "turntables" });
}

export async function deleteTurntable(id: string) {
  await del(id, turntables());
  notify({ store: "turntables" });
}

export type Backup = {
  app: "vinis";
  version: 1;
  exportedAt: string;
  records: VinylRecord[];
  turntables: Turntable[];
};

export async function exportBackup(): Promise<Backup> {
  return {
    app: "vinis",
    version: 1,
    exportedAt: new Date().toISOString(),
    records: await listRecords(),
    turntables: await listTurntables(),
  };
}

export async function importBackup(data: Backup, mode: "merge" | "replace") {
  if (data?.app !== "vinis" || !Array.isArray(data.records)) {
    throw new Error("Esse arquivo não é um backup do Vinis.");
  }
  if (mode === "replace") {
    await clear(records());
    await clear(turntables());
  }
  await setMany(data.records.map((r) => [r.id, r]), records());
  await setMany((data.turntables ?? []).map((t) => [t.id, t]), turntables());
  notify({ store: "records" });
  notify({ store: "turntables" });
}

/**
 * Lê dados do IndexedDB e acompanha as mudanças. Reler a coleção inteira a cada toque é caro
 * (as fotos próprias ficam dentro dos discos), então, quando dá, só a mudança é aplicada.
 */
function useLive<T>(store: Change["store"], loader: () => Promise<T>, initial: T, apply?: (data: T, change: Change) => T) {
  const [data, setData] = useState<T>(initial);
  const [ready, setReady] = useState(false);
  const load = useCallback(loader, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let alive = true;
    let reading = 0; // leituras em andamento
    let last = 0; // só a leitura mais nova vale
    const run = () => {
      const turn = ++last;
      reading++;
      load()
        .then((value) => {
          if (!alive || turn !== last) return;
          setData(value);
          setReady(true);
        })
        .finally(() => reading--);
    };
    const onChange = (event: Event) => {
      const change = (event as CustomEvent<Change>).detail;
      if (change.store !== store) return;
      // Uma leitura em andamento pode ter começado antes desta mudança: nesse caso, lê de novo.
      if (apply && !reading && (change.put || change.del)) setData((current) => apply(current, change));
      else run();
    };
    run();
    window.addEventListener(CHANGE_EVENT, onChange);
    return () => {
      alive = false;
      window.removeEventListener(CHANGE_EVENT, onChange);
    };
  }, [load, store, apply]);

  return { data, ready };
}

export function useRecords() {
  return useLive("records", listRecords, [] as VinylRecord[], applyChange);
}

export function useTurntables() {
  return useLive("turntables", listTurntables, [] as Turntable[]);
}

export function useRecord(id: string) {
  const [record, setRecord] = useState<VinylRecord | null | undefined>(undefined);
  useEffect(() => {
    let alive = true;
    const run = () => getRecord(id).then((r) => alive && setRecord(r ?? null));
    run();
    window.addEventListener(CHANGE_EVENT, run);
    return () => {
      alive = false;
      window.removeEventListener(CHANGE_EVENT, run);
    };
  }, [id]);
  return record;
}
