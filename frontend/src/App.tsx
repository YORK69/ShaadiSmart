import { useCallback, useEffect, useState } from "react";
import {
  ApiClientError,
  checkBackendHealth,
  solveSeatingApi,
  validateSeatingApi,
} from "./api/client";
import { Layout } from "./components/Layout";
import type {
  AppSection,
  BackendConnectionState,
  Guest,
  SolverConfig,
  Table,
  WorkspaceState,
} from "./types/seating";
import {
  buildExportJson,
  createEmptyWorkspace,
  createSampleWeddingWorkspace,
  loadWorkspaceFromStorage,
  parseImportedWorkspaceJson,
  saveWorkspaceToStorage,
} from "./utils/storage";
import { FinalArrangementView } from "./views/FinalArrangementView";
import { GuestsView } from "./views/GuestsView";
import { OverviewView } from "./views/OverviewView";
import { SeatingPlannerView } from "./views/SeatingPlannerView";
import { TablesView } from "./views/TablesView";

export function App() {
  const [workspace, setWorkspace] = useState<WorkspaceState>(() =>
    loadWorkspaceFromStorage()
  );
  const [activeSection, setActiveSection] = useState<AppSection>("overview");
  const [connection, setConnection] = useState<BackendConnectionState>({
    status: "checking",
  });

  const [isSolving, setIsSolving] = useState(false);
  const [solveError, setSolveError] = useState<string | null>(null);

  const [isValidating, setIsValidating] = useState(false);
  const [validateError, setValidateError] = useState<string | null>(null);

  useEffect(() => {
    saveWorkspaceToStorage(workspace);
  }, [workspace]);

  const refreshHealth = useCallback(async () => {
    setConnection({ status: "checking" });
    try {
      const health = await checkBackendHealth();
      setConnection({ status: "connected", health });
    } catch (err) {
      setConnection({
        status: "unavailable",
        message:
          err instanceof Error
            ? err.message
            : "Unable to connect to the backend server.",
      });
    }
  }, []);

  useEffect(() => {
    void refreshHealth();
  }, [refreshHealth]);

  const handleSaveGuest = (guest: Guest, isEdit: boolean) => {
    setSolveError(null);
    setValidateError(null);
    setWorkspace((prev) => ({
      ...prev,
      guests: isEdit
        ? prev.guests.map((g) => (g.id === guest.id ? guest : g))
        : [...prev.guests, guest],
      latestResult: null,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleDeleteGuest = (guestId: string) => {
    setSolveError(null);
    setValidateError(null);
    setWorkspace((prev) => ({
      ...prev,
      guests: prev.guests.filter((g) => g.id !== guestId),
      must_sit_together: prev.must_sit_together
        .map((group) => group.filter((id) => id !== guestId))
        .filter((group) => group.length >= 2),
      must_sit_apart: prev.must_sit_apart.filter(
        ([a, b]) => a !== guestId && b !== guestId
      ),
      latestResult: null,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleSaveTable = (table: Table, isEdit: boolean) => {
    setSolveError(null);
    setValidateError(null);
    setWorkspace((prev) => ({
      ...prev,
      tables: isEdit
        ? prev.tables.map((t) => (t.id === table.id ? table : t))
        : [...prev.tables, table],
      latestResult: null,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleDeleteTable = (tableId: string) => {
    setSolveError(null);
    setValidateError(null);
    setWorkspace((prev) => ({
      ...prev,
      tables: prev.tables.filter((t) => t.id !== tableId),
      guests: prev.guests.map((g) => ({
        ...g,
        preferred_table_id:
          g.preferred_table_id === tableId ? null : g.preferred_table_id,
        allowed_table_ids: g.allowed_table_ids
          ? g.allowed_table_ids.filter((id) => id !== tableId)
          : null,
        excluded_table_ids: g.excluded_table_ids.filter((id) => id !== tableId),
      })),
      latestResult: null,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleAddTogetherGroup = (guestIds: string[]) => {
    setWorkspace((prev) => ({
      ...prev,
      must_sit_together: [...prev.must_sit_together, guestIds],
      latestResult: null,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleRemoveTogetherGroup = (index: number) => {
    setWorkspace((prev) => ({
      ...prev,
      must_sit_together: prev.must_sit_together.filter((_, i) => i !== index),
      latestResult: null,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleAddApartPair = (pair: [string, string]) => {
    setWorkspace((prev) => ({
      ...prev,
      must_sit_apart: [...prev.must_sit_apart, pair],
      latestResult: null,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleRemoveApartPair = (index: number) => {
    setWorkspace((prev) => ({
      ...prev,
      must_sit_apart: prev.must_sit_apart.filter((_, i) => i !== index),
      latestResult: null,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleUpdateConfig = (config: SolverConfig) => {
    setWorkspace((prev) => ({ ...prev, config }));
  };

  const handleGenerateSeating = async () => {
    setSolveError(null);
    setValidateError(null);
    setIsSolving(true);
    try {
      const result = await solveSeatingApi({
        guests: workspace.guests,
        tables: workspace.tables,
        must_sit_together: workspace.must_sit_together,
        must_sit_apart: workspace.must_sit_apart,
        config: workspace.config,
      });
      setWorkspace((prev) => ({
        ...prev,
        latestResult: result,
        manualAssignments: null,
        latestValidation: null,
      }));
      setActiveSection("arrangement");
      // Refresh health silently if a solve succeeded after an earlier offline notice.
      if (connection.status === "unavailable") {
        void refreshHealth();
      }
    } catch (err) {
      if (err instanceof ApiClientError && err.isNetworkError) {
        setConnection({ status: "unavailable", message: err.message });
      }
      setSolveError(
        err instanceof Error
          ? err.message
          : "Failed to generate seating arrangement."
      );
    } finally {
      setIsSolving(false);
    }
  };

  const handleManualMoveGuest = (guestId: string, tableId: string) => {
    setValidateError(null);
    setWorkspace((prev) => {
      const base =
        prev.manualAssignments ??
        (prev.latestResult?.status === "success"
          ? prev.latestResult.assignments
          : {});
      return {
        ...prev,
        manualAssignments: {
          ...base,
          [guestId]: tableId,
        },
        latestValidation: null,
      };
    });
  };

  const handleResetManualEdits = () => {
    setValidateError(null);
    setWorkspace((prev) => ({
      ...prev,
      manualAssignments: null,
      latestValidation: null,
    }));
  };

  const handleRevalidate = async () => {
    const assignments =
      workspace.manualAssignments ??
      (workspace.latestResult?.status === "success"
        ? workspace.latestResult.assignments
        : null);
    if (!assignments) return;

    setValidateError(null);
    setIsValidating(true);
    try {
      const report = await validateSeatingApi({
        problem: {
          guests: workspace.guests,
          tables: workspace.tables,
          must_sit_together: workspace.must_sit_together,
          must_sit_apart: workspace.must_sit_apart,
        },
        assignments,
      });
      setWorkspace((prev) => ({
        ...prev,
        latestValidation: report,
      }));
    } catch (err) {
      if (err instanceof ApiClientError && err.isNetworkError) {
        setConnection({ status: "unavailable", message: err.message });
      }
      setValidateError(
        err instanceof Error
          ? err.message
          : "Failed to validate seating arrangement."
      );
    } finally {
      setIsValidating(false);
    }
  };

  const handleLoadSample = () => {
    setSolveError(null);
    setValidateError(null);
    setWorkspace(createSampleWeddingWorkspace());
  };

  const handleClearWorkspace = () => {
    setSolveError(null);
    setValidateError(null);
    setWorkspace(createEmptyWorkspace());
  };

  const handleImportJson = (text: string) => {
    const imported = parseImportedWorkspaceJson(text);
    setSolveError(null);
    setValidateError(null);
    setWorkspace(imported);
  };

  const handleExportJson = () => {
    const json = buildExportJson(workspace);
    const blob = new Blob([json], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "shaadismart-seating-plan.json";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <Layout
      activeSection={activeSection}
      onNavigate={setActiveSection}
      connection={connection}
      onRetryHealth={() => void refreshHealth()}
      guestCount={workspace.guests.length}
      tableCount={workspace.tables.length}
      hasArrangement={workspace.latestResult?.status === "success"}
    >
      {activeSection === "overview" && (
        <OverviewView
          workspace={workspace}
          onNavigate={setActiveSection}
          onLoadSample={handleLoadSample}
          onClearWorkspace={handleClearWorkspace}
          onImportJson={handleImportJson}
          onExportJson={handleExportJson}
        />
      )}

      {activeSection === "guests" && (
        <GuestsView
          guests={workspace.guests}
          tables={workspace.tables}
          onSaveGuest={handleSaveGuest}
          onDeleteGuest={handleDeleteGuest}
          onNavigate={setActiveSection}
        />
      )}

      {activeSection === "tables" && (
        <TablesView
          tables={workspace.tables}
          guestCount={workspace.guests.length}
          onSaveTable={handleSaveTable}
          onDeleteTable={handleDeleteTable}
          onNavigate={setActiveSection}
        />
      )}

      {activeSection === "planner" && (
        <SeatingPlannerView
          guests={workspace.guests}
          tables={workspace.tables}
          mustSitTogether={workspace.must_sit_together}
          mustSitApart={workspace.must_sit_apart}
          config={workspace.config}
          connection={connection}
          isSolving={isSolving}
          solveError={solveError}
          onAddTogetherGroup={handleAddTogetherGroup}
          onRemoveTogetherGroup={handleRemoveTogetherGroup}
          onAddApartPair={handleAddApartPair}
          onRemoveApartPair={handleRemoveApartPair}
          onUpdateConfig={handleUpdateConfig}
          onGenerateSeating={() => void handleGenerateSeating()}
          onNavigate={setActiveSection}
        />
      )}

      {activeSection === "arrangement" && (
        <FinalArrangementView
          guests={workspace.guests}
          tables={workspace.tables}
          latestResult={workspace.latestResult}
          manualAssignments={workspace.manualAssignments}
          latestValidation={workspace.latestValidation}
          isValidating={isValidating}
          validateError={validateError}
          onManualMoveGuest={handleManualMoveGuest}
          onResetManualEdits={handleResetManualEdits}
          onRevalidate={() => void handleRevalidate()}
          onExportJson={handleExportJson}
          onNavigate={setActiveSection}
        />
      )}
    </Layout>
  );
}

export default App;
