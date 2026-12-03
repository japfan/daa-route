import java.io.File;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;


public class ACVRP_Solver {

    static int N;                  // Jumlah pelanggan (otomatis dari sheet Demand)
    static int CAPACITY;           // Kapasitas maksimal per motor (otomatis dari sheet Kendaraan)
    static String[] NODE_NAMES;    // ["D0", "C1", ..., "Cn"]
    static int[] DEMAND;           // Demand paket (index 0 = D0 = 0, index 1..N = C1..Cn)
    static double[][] DIST;        // Matriks Jarak asimetris (meter) dari sheet "Matriks Jarak"

    static class Result {
        String methodName;
        double bestDist;
        List<Integer> bestRoute1;
        List<Integer> bestRoute2;
        long nodesExplored;
        double elapsedMs;
    }

    private double bestDist;
    private List<Integer> bestRoute1;
    private List<Integer> bestRoute2;
    private long nodesExplored;
    private boolean usePruning;

    // ==================== AUTO-LOAD XLSX (PURE JAVA) ====================

    private static int colRefToIndex(String cellRef) {
        int col = 0;
        for (int i = 0; i < cellRef.length(); i++) {
            char ch = cellRef.charAt(i);
            if (Character.isLetter(ch)) {
                col = col * 26 + (Character.toUpperCase(ch) - 'A' + 1);
            } else {
                break;
            }
        }
        return col - 1;
    }

    private static List<String> readSharedStrings(ZipFile zip, DocumentBuilder db) throws Exception {
        List<String> strings = new ArrayList<>();
        ZipEntry entry = zip.getEntry("xl/sharedStrings.xml");
        if (entry == null) return strings;

        try (InputStream is = zip.getInputStream(entry)) {
            Document doc = db.parse(is);
            NodeList siList = doc.getElementsByTagName("si");
            for (int i = 0; i < siList.getLength(); i++) {
                Element si = (Element) siList.item(i);
                NodeList tList = si.getElementsByTagName("t");
                StringBuilder sb = new StringBuilder();
                for (int j = 0; j < tList.getLength(); j++) {
                    sb.append(tList.item(j).getTextContent());
                }
                strings.add(sb.toString());
            }
        }
        return strings;
    }

    private static Map<String, String> mapSheetPaths(ZipFile zip, DocumentBuilder db) throws Exception {
        Map<String, String> rIdToTarget = new HashMap<>();
        try (InputStream is = zip.getInputStream(zip.getEntry("xl/_rels/workbook.xml.rels"))) {
            Document doc = db.parse(is);
            NodeList rels = doc.getElementsByTagName("Relationship");
            for (int i = 0; i < rels.getLength(); i++) {
                Element rel = (Element) rels.item(i);
                String target = rel.getAttribute("Target");
                if (!target.startsWith("xl/")) {
                    target = "xl/" + target;
                }
                rIdToTarget.put(rel.getAttribute("Id"), target);
            }
        }

        Map<String, String> sheetToPath = new HashMap<>();
        try (InputStream is = zip.getInputStream(zip.getEntry("xl/workbook.xml"))) {
            Document doc = db.parse(is);
            NodeList sheets = doc.getElementsByTagName("sheet");
            for (int i = 0; i < sheets.getLength(); i++) {
                Element sh = (Element) sheets.item(i);
                String name = sh.getAttribute("name");
                String rId = sh.getAttribute("r:id");
                sheetToPath.put(name, rIdToTarget.get(rId));
            }
        }
        return sheetToPath;
    }

    private static List<List<String>> readSheetRows(
            ZipFile zip, DocumentBuilder db, String sheetPath, List<String> sharedStrings) throws Exception {
        List<List<String>> rows = new ArrayList<>();
        try (InputStream is = zip.getInputStream(zip.getEntry(sheetPath))) {
            Document doc = db.parse(is);
            NodeList rowNodes = doc.getElementsByTagName("row");
            for (int r = 0; r < rowNodes.getLength(); r++) {
                Element rowEl = (Element) rowNodes.item(r);
                NodeList cellNodes = rowEl.getElementsByTagName("c");
                List<String> rowData = new ArrayList<>();

                for (int c = 0; c < cellNodes.getLength(); c++) {
                    Element cellEl = (Element) cellNodes.item(c);
                    String ref = cellEl.getAttribute("r");
                    int colIdx = colRefToIndex(ref);
                    while (rowData.size() <= colIdx) {
                        rowData.add("");
                    }

                    String type = cellEl.getAttribute("t");
                    NodeList vNodes = cellEl.getElementsByTagName("v");
                    String val = vNodes.getLength() > 0 ? vNodes.item(0).getTextContent() : "";

                    if ("s".equals(type) && !val.isEmpty()) {
                        val = sharedStrings.get(Integer.parseInt(val));
                    }
                    rowData.set(colIdx, val.trim());
                }
                rows.add(rowData);
            }
        }
        return rows;
    }

    public static void loadFromExcel(String xlsxPath) throws Exception {
        File file = new File(xlsxPath);
        if (!file.exists()) {
            throw new IllegalArgumentException("File Excel tidak ditemukan: " + file.getAbsolutePath());
        }

        DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
        DocumentBuilder db = dbf.newDocumentBuilder();

        try (ZipFile zip = new ZipFile(file)) {
            List<String> sharedStrings = readSharedStrings(zip, db);
            Map<String, String> sheetPaths = mapSheetPaths(zip, db);

            // 1. Baca Kapasitas dari sheet "Kendaraan" (ambil kapasitas V1)
            List<List<String>> kendRows = readSheetRows(zip, db, sheetPaths.get("Kendaraan"), sharedStrings);
            CAPACITY = (int) Math.round(Double.parseDouble(kendRows.get(1).get(2)));

            // 2. Baca Demand dari sheet "Demand"
            List<List<String>> demRows = readSheetRows(zip, db, sheetPaths.get("Demand"), sharedStrings);
            List<String> custIds = new ArrayList<>();
            List<Integer> custDemands = new ArrayList<>();
            for (int r = 1; r < demRows.size(); r++) {
                List<String> row = demRows.get(r);
                if (row.size() < 3 || row.get(0).isEmpty()) break;
                String id = row.get(0);
                if (!id.startsWith("C")) break;
                custIds.add(id);
                custDemands.add((int) Math.round(Double.parseDouble(row.get(2))));
            }

            N = custIds.size();
            NODE_NAMES = new String[N + 1];
            NODE_NAMES[0] = "D0";
            DEMAND = new int[N + 1];
            DEMAND[0] = 0;
            for (int i = 0; i < N; i++) {
                NODE_NAMES[i + 1] = custIds.get(i);
                DEMAND[i + 1] = custDemands.get(i);
            }

            // 3. Baca Matriks Jarak dari sheet "Matriks Jarak"
            List<List<String>> matRows = readSheetRows(zip, db, sheetPaths.get("Matriks Jarak"), sharedStrings);
            DIST = new double[N + 1][N + 1];
            for (int i = 0; i <= N; i++) {
                List<String> row = matRows.get(i + 1); // baris 0 adalah header
                for (int j = 0; j <= N; j++) {
                    DIST[i][j] = Double.parseDouble(row.get(j + 1)); // kolom 0 adalah label Dari/Ke
                }
            }
        }
    }

    // ==================== ALGORITMA ACVRP ====================

    public Result solve(boolean usePruning, String methodName) {
        this.usePruning = usePruning;
        this.bestDist = Double.POSITIVE_INFINITY;
        this.bestRoute1 = new ArrayList<>();
        this.bestRoute2 = new ArrayList<>();
        this.nodesExplored = 0;

        boolean[] visited = new boolean[N + 1];
        List<Integer> route1 = new ArrayList<>();
        List<Integer> route2 = new ArrayList<>();

        int totalDemand = 0;
        for (int i = 1; i <= N; i++) {
            totalDemand += DEMAND[i];
        }

        long startTime = System.nanoTime();
        backtrack(1, 0, 0, 0.0, 0, totalDemand, visited, route1, route2);
        long endTime = System.nanoTime();

        Result res = new Result();
        res.methodName = methodName;
        res.bestDist = bestDist;
        res.bestRoute1 = bestRoute1;
        res.bestRoute2 = bestRoute2;
        res.nodesExplored = nodesExplored;
        res.elapsedMs = (endTime - startTime) / 1_000_000.0;
        return res;
    }

    private void backtrack(
            int vehicle,
            int currNode,
            int currLoad,
            double currDist,
            int visitedCount,
            int remDemand,
            boolean[] visited,
            List<Integer> route1,
            List<Integer> route2
    ) {
        nodesExplored++;

        // [PRUNING 1] Distance Bound Pruning
        if (usePruning && currDist >= bestDist) {
            return;
        }

        // [BASE CASE] Semua pelanggan sudah dikunjungi
        if (visitedCount == N) {
            double totalDist = currDist + DIST[currNode][0];
            if (totalDist < bestDist) {
                bestDist = totalDist;
                bestRoute1 = new ArrayList<>(route1);
                bestRoute2 = new ArrayList<>(route2);
            }
            return;
        }

        // [OPSI A] Kunjungi neighbor node pelanggan berikutnya dengan kendaraan aktif
        for (int nextNode = 1; nextNode <= N; nextNode++) {
            if (!visited[nextNode]) {
                if (currLoad + DEMAND[nextNode] <= CAPACITY) {
                    // [PRUNING 2] Symmetry Breaking: node pertama V2 > node pertama V1
                    if (usePruning && vehicle == 2 && route2.isEmpty() && nextNode < route1.get(0)) {
                        continue;
                    }

                    double newDist = currDist + DIST[currNode][nextNode];
                    // [PRUNING 3] Bound check sebelum masuk rekursi
                    if (usePruning && newDist >= bestDist) {
                        continue;
                    }

                    visited[nextNode] = true;
                    if (vehicle == 1) {
                        route1.add(nextNode);
                    } else {
                        route2.add(nextNode);
                    }

                    backtrack(
                        vehicle,
                        nextNode,
                        currLoad + DEMAND[nextNode],
                        newDist,
                        visitedCount + 1,
                        remDemand - DEMAND[nextNode],
                        visited,
                        route1,
                        route2
                    );

                    // Undo (Backtrack)
                    if (vehicle == 1) {
                        route1.remove(route1.size() - 1);
                    } else {
                        route2.remove(route2.size() - 1);
                    }
                    visited[nextNode] = false;
                }
            }
        }

        // [OPSI B] Akhiri rute V1 (kembali ke D0) dan beralih ke V2
        if (vehicle == 1 && !route1.isEmpty()) {
            // [PRUNING 4] Remaining Capacity Pruning
            if (usePruning && remDemand > CAPACITY) {
                return;
            }

            double returnDist = currDist + DIST[currNode][0];
            if (usePruning && returnDist >= bestDist) {
                return;
            }

            backtrack(2, 0, 0, returnDist, visitedCount, remDemand, visited, route1, route2);
        }
    }

    private static double computeRouteDistance(List<Integer> route) {
        if (route.isEmpty()) return 0.0;
        double dist = DIST[0][route.get(0)];
        for (int i = 0; i < route.size() - 1; i++) {
            dist += DIST[route.get(i)][route.get(i + 1)];
        }
        dist += DIST[route.get(route.size() - 1)][0];
        return dist;
    }

    private static int computeRouteLoad(List<Integer> route) {
        int load = 0;
        for (int node : route) {
            load += DEMAND[node];
        }
        return load;
    }

    private static String formatRoute(List<Integer> route) {
        StringBuilder sb = new StringBuilder("D0");
        for (int node : route) {
            sb.append(" -> ").append(NODE_NAMES[node]);
        }
        sb.append(" -> D0");
        return sb.toString();
    }

    private static void printResult(Result res) {
        double d1 = computeRouteDistance(res.bestRoute1);
        double d2 = computeRouteDistance(res.bestRoute2);
        int l1 = computeRouteLoad(res.bestRoute1);
        int l2 = computeRouteLoad(res.bestRoute2);

        System.out.println("=== " + res.methodName + " ===");
        System.out.printf("V1 Rute  : %s%n", formatRoute(res.bestRoute1));
        System.out.printf("V1 Muatan: %d / %d paket | Jarak: %.1f m%n", l1, CAPACITY, d1);
        System.out.printf("V2 Rute  : %s%n", formatRoute(res.bestRoute2));
        System.out.printf("V2 Muatan: %d / %d paket | Jarak: %.1f m%n", l2, CAPACITY, d2);
        System.out.printf("Total Jarak   : %.1f m (%.3f km)%n", res.bestDist, res.bestDist / 1000.0);
        System.out.printf("Nodes Explored: %,d state%n", res.nodesExplored);
        System.out.printf("Waktu Eksekusi: %.2f ms%n%n", res.elapsedMs);
    }

    public static void main(String[] args) {
        String excelPath = args.length > 0 ? args[0] : "Dataset_VRP_Surakarta_v3.xlsx";

        try {
            loadFromExcel(excelPath);
            System.out.printf("Berhasil auto-load '%s' (%d pelanggan, kapasitas %d paket/motor)%n%n",
                    excelPath, N, CAPACITY);
        } catch (Exception e) {
            System.err.println("Gagal membaca file Excel: " + e.getMessage());
            return;
        }

        ACVRP_Solver solver = new ACVRP_Solver();

        Result pruned = solver.solve(true, "Backtracking + Pruning");
        printResult(pruned);

        Result brute = solver.solve(false, "Brute Force (Tanpa Pruning)");
        printResult(brute);

        double prunedPct = 100.0 * (1.0 - ((double) pruned.nodesExplored / brute.nodesExplored));
        double speedup = brute.elapsedMs / pruned.elapsedMs;
        System.out.println("=== Ringkasan Perbandingan ===");
        System.out.printf("Selisih Jarak Optimal : %.2f m (identik = valid eksak)%n",
                Math.abs(pruned.bestDist - brute.bestDist));
        System.out.printf("Reduksi Search Space  : %.4f%% state dipangkas%n", prunedPct);
        System.out.printf("Percepatan (Speedup)  : %.2fx lebih cepat%n", speedup);
    }
}