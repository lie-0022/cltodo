// 클투두 — 화면 위에 늘 떠 있는 작은 할일 창 (macOS)
//
// 왜 이렇게 만들었나 (자세한 건 CLAUDE.md):
// - Claude 앱 옆 패널은 다른 앱으로 넘어가면 안 보인다 → 다른 창보다 늘 위에 뜨는 NSPanel(.floating)
// - 맥 바탕화면 위젯은 다른 창에 가려진다 → 쓰지 않는다
// - 데이터는 JSON 파일 하나(data/todos.json)를 위젯과 Claude(scripts/todo.py)가 같이 고친다.
//   위젯은 1초마다 파일 수정 시각을 보고 바뀌면 다시 읽는다 → Claude가 고치면 바로 보인다.
// - 12/3 사용자 「좀 안 보임」 → 배경 거의 불투명, 글씨 키움, 글자 배율(90~150%, ⌘= ⌘- ⌘0)

import AppKit
import Combine
import Darwin
import SwiftUI

// MARK: - 날짜

enum Day {
    static let isoDay: DateFormatter = {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = TimeZone.current
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()
    static let label: DateFormatter = {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "ko_KR")
        f.timeZone = TimeZone.current
        f.dateFormat = "M/d(E)"
        return f
    }()
    static let stamp: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        f.timeZone = TimeZone.current
        return f
    }()

    static func string(_ d: Date) -> String { isoDay.string(from: d) }
    static func date(_ s: String) -> Date? { isoDay.date(from: s) }
    static func today() -> String { string(Date()) }
    static func now() -> String { stamp.string(from: Date()) }
    /// s(yyyy-MM-dd)에서 n일 뒤. s가 없으면 오늘 기준.
    static func offset(_ n: Int, from s: String? = nil) -> String {
        let base = s.flatMap { Day.date($0) } ?? Date()
        let d = Calendar(identifier: .gregorian).date(byAdding: .day, value: n, to: base) ?? base
        return string(d)
    }
    /// "2026-12-07" → "12/7(월)"
    static func pretty(_ s: String) -> String { date(s).map { label.string(from: $0) } ?? s }
}

// MARK: - 색 (라이트·다크에서 둘 다 잘 읽히게 진하기를 따로 둔다)
// ※ 색·글자·여백을 바꾸면 윈도우(windows/cltodo.pyw 의 COLORS·FONTS·SPEC)와 docs/DESIGN.md 도 같이 바꾼다.

enum Palette {
    static func dyn(_ light: NSColor, _ dark: NSColor) -> Color {
        Color(nsColor: NSColor(name: nil) { ap in
            ap.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua ? dark : light
        })
    }
    static let red = dyn(NSColor(srgbRed: 0.78, green: 0.13, blue: 0.13, alpha: 1),
                         NSColor(srgbRed: 1.00, green: 0.45, blue: 0.43, alpha: 1))
    static let orange = dyn(NSColor(srgbRed: 0.70, green: 0.36, blue: 0.00, alpha: 1),
                            NSColor(srgbRed: 1.00, green: 0.72, blue: 0.30, alpha: 1))
    static let blue = dyn(NSColor(srgbRed: 0.00, green: 0.36, blue: 0.82, alpha: 1),
                          NSColor(srgbRed: 0.45, green: 0.72, blue: 1.00, alpha: 1))
    static let green = dyn(NSColor(srgbRed: 0.12, green: 0.50, blue: 0.20, alpha: 1),
                           NSColor(srgbRed: 0.40, green: 0.82, blue: 0.45, alpha: 1))
    static let gray = dyn(NSColor(white: 0.40, alpha: 1), NSColor(white: 0.72, alpha: 1))
    static let memo = Color.primary.opacity(0.72)          // 메모 글씨: .secondary보다 진하게
    static let line = Color.primary.opacity(0.09)          // 항목 사이 구분선
    static let sectionFill = Color.primary.opacity(0.06)   // 분류 머리 띠
    static let background = Color(nsColor: .windowBackgroundColor).opacity(0.97)  // 뒤 화면이 비치지 않게
}

// MARK: - 글자 배율 (모든 글씨·여백·아이콘에 곱한다)

private struct UIScaleKey: EnvironmentKey { static let defaultValue: CGFloat = 1 }
extension EnvironmentValues {
    var uiScale: CGFloat {
        get { self[UIScaleKey.self] }
        set { self[UIScaleKey.self] = newValue }
    }
}

/// 모양 설정: 둥글게(기본) / 네모(개발자 도구). 네모면 띠·칩·편집 칸 모서리를 각지게, 체크를 네모 칸으로,
/// 캐릭터를 예전 윈도우 모양(2차 곡선 모서리)으로 그린다. 윈도우 App.square 와 같은 규칙(docs/DESIGN.md 「모양 두 가지」)
private struct BoxyKey: EnvironmentKey { static let defaultValue = false }
extension EnvironmentValues {
    var boxy: Bool {
        get { self[BoxyKey.self] }
        set { self[BoxyKey.self] = newValue }
    }
}
/// 둥근 네모(네모 모양이면 모서리 0)
func box(_ r: CGFloat, _ boxy: Bool) -> RoundedRectangle { RoundedRectangle(cornerRadius: boxy ? 0 : r) }
/// 알약 모양(네모 모양이면 그냥 네모)
func pill(_ boxy: Bool) -> AnyShape { boxy ? AnyShape(Rectangle()) : AnyShape(Capsule()) }

/// 100% 기준 글자 크기(pt)
enum Size {
    static let headerTitle: CGFloat = 16
    static let headerDate: CGFloat = 13.5
    static let section: CGFloat = 14
    static let count: CGFloat = 12
    static let title: CGFloat = 14
    static let memo: CGFloat = 12.5
    static let small: CGFloat = 11.5     // 분류 태그·상태 칩·마감
    static let check: CGFloat = 17
    static let minWidth: CGFloat = 260   // 창 최소 폭(배율 곱함)
    static let defaultWidth: CGFloat = 360
    static let pet: CGFloat = 76         // 캐릭터 모드 창 한 변(배율 곱함)
}

// MARK: - 데이터

enum Status: String, CaseIterable {
    case todo, doing, waiting, done

    init(raw: String) { self = Status(rawValue: raw) ?? .todo }

    var label: String {
        switch self {
        case .todo: return "할 일"
        case .doing: return "하는 중"
        case .waiting: return "답 기다림"
        case .done: return "끝"
        }
    }
    var color: Color {
        switch self {
        case .todo: return Palette.gray
        case .doing: return Palette.blue
        case .waiting: return Palette.orange
        case .done: return Palette.green
        }
    }
}

struct TodoItem: Codable, Identifiable, Equatable {
    var id: String
    var cat: String
    var title: String
    var due: String?        // "yyyy-MM-dd" 또는 없음
    var status: String      // todo | doing | waiting | done
    var memo: String
    var created: String
    var done_at: String?
    var project: String?    // 어느 프로젝트(폴더) 일인지 — Claude가 붙인다. 없어도 됨

    enum CodingKeys: String, CodingKey { case id, cat, title, due, status, memo, created, done_at, project }

    init(cat: String) {
        id = TodoItem.newID()
        self.cat = cat
        title = ""
        due = nil
        status = Status.todo.rawValue
        memo = ""
        created = Day.now()
        done_at = nil
    }

    // 손으로 고친 파일에 칸이 빠져 있어도 읽히게 하나하나 기본값을 둔다
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = (try? c.decode(String.self, forKey: .id)) ?? TodoItem.newID()
        cat = (try? c.decode(String.self, forKey: .cat)) ?? "기타"
        title = (try? c.decode(String.self, forKey: .title)) ?? ""
        let d = (try? c.decodeIfPresent(String.self, forKey: .due)) ?? nil
        due = (d ?? "").isEmpty ? nil : d
        status = (try? c.decode(String.self, forKey: .status)) ?? Status.todo.rawValue
        memo = (try? c.decode(String.self, forKey: .memo)) ?? ""
        created = (try? c.decode(String.self, forKey: .created)) ?? ""
        done_at = (try? c.decodeIfPresent(String.self, forKey: .done_at)) ?? nil
        let p = (try? c.decodeIfPresent(String.self, forKey: .project)) ?? nil
        project = (p ?? "").isEmpty ? nil : p
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(id, forKey: .id)
        try c.encode(cat, forKey: .cat)
        try c.encode(title, forKey: .title)
        try c.encode(due, forKey: .due)
        try c.encode(status, forKey: .status)
        try c.encode(memo, forKey: .memo)
        try c.encode(created, forKey: .created)
        try c.encode(done_at, forKey: .done_at)
        try c.encodeIfPresent(project, forKey: .project)   // 위젯이 고쳐 써도 프로젝트 표시가 지워지지 않게
    }

    var st: Status { Status(raw: status) }
    var isDone: Bool { status == Status.done.rawValue }

    static func newID() -> String {
        String(UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased().prefix(6))
    }
}

struct TodoData: Codable, Equatable {
    static let defaultCategories = ["일", "개인", "기타"]   // 처음 깔았을 때. 분류는 todo.py cats add 로 늘린다
    var categories: [String]
    var items: [TodoItem]

    enum CodingKeys: String, CodingKey { case categories, items }

    init(categories: [String] = TodoData.defaultCategories, items: [TodoItem] = []) {
        self.categories = categories
        self.items = items
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        categories = (try? c.decode([String].self, forKey: .categories)) ?? TodoData.defaultCategories
        items = try c.decode([TodoItem].self, forKey: .items)   // 이게 안 읽히면 파일이 깨진 것 → 덮어쓰지 않는다
    }
}

// MARK: - 저장소 (파일 하나를 읽고 쓰고 지켜본다)

/// 편집 펼침에서 실제로 바뀐 칸만 담는다(nil = 안 바뀜). due는 .some(nil) = 마감 없앰
struct TodoPatch {
    var title: String? = nil
    var memo: String? = nil
    var due: String?? = nil
    var status: String? = nil
    var cat: String? = nil
    var isEmpty: Bool { title == nil && memo == nil && due == nil && status == nil && cat == nil }
}

final class TodoStore: ObservableObject {
    struct FileStamp: Equatable { let mod: Date; let size: Int }

    @Published private(set) var data = TodoData()
    @Published private(set) var today = Day.today()
    @Published private(set) var problem: String? = nil

    let url: URL
    private var lastStamp: FileStamp? = nil
    private var timer: Timer?
    private let debug = ProcessInfo.processInfo.environment["CLTODO_DEBUG"] != nil
    /// todo.py 와 같은 잠금 파일 — 둘이 동시에 「읽고-고치고-쓰기」를 해도 서로 지우지 않게
    private var lockPath: String { url.deletingLastPathComponent().appendingPathComponent(".todos.lock").path }

    init(url: URL) {
        self.url = url
        let fm = FileManager.default
        try? fm.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        if fm.fileExists(atPath: url.path) {
            load()
        } else {
            mutate { _ in true }   // 빈 파일 만들기
        }
    }

    private func log(_ m: String) {
        if debug { FileHandle.standardError.write(("[클투두] " + m + "\n").data(using: .utf8)!) }
    }

    func startWatching() {
        timer = Timer.scheduledTimer(withTimeInterval: 1.0, repeats: true) { [weak self] _ in self?.tick() }
    }

    private func stamp() -> FileStamp? {
        guard let a = try? FileManager.default.attributesOfItem(atPath: url.path),
              let m = a[.modificationDate] as? Date else { return nil }
        return FileStamp(mod: m, size: (a[.size] as? NSNumber)?.intValue ?? 0)
    }

    private func tick() {
        let t = Day.today()
        if t != today { today = t }                 // 자정 넘으면 「오늘·밀린 것」이 바뀐다
        if let s = stamp(), s != lastStamp { load() }
    }

    private func readFile() throws -> TodoData {
        let raw = try Data(contentsOf: url)
        return try JSONDecoder().decode(TodoData.self, from: raw)
    }

    func load() {
        let s = stamp()
        guard FileManager.default.fileExists(atPath: url.path) else {
            problem = "데이터 파일을 열지 못했어요"
            return
        }
        do {
            let d = try readFile()
            if d != data { data = d }
            problem = nil
            log("다시 읽음: \(d.items.count)개 (안 끝난 것 \(d.items.filter { !$0.isDone }.count))")
        } catch {
            problem = "데이터 파일 형식이 깨졌어요 — 고칠 때까지 저장하지 않아요"
            log("읽기 실패: \(error)")
        }
        lastStamp = s
    }

    private func withFileLock(_ body: () -> Void) {
        let fd = Darwin.open(lockPath, O_CREAT | O_RDWR, 0o644)
        if fd >= 0 { flock(fd, LOCK_EX) }
        defer { if fd >= 0 { flock(fd, LOCK_UN); close(fd) } }
        body()
    }

    /// 잠그고 → 파일의 최신 내용을 다시 읽고 → 그 위에 f 를 적용하고 → 바뀐 게 있을 때만 원자적으로 쓴다.
    /// 메모리에 있던 옛 내용으로 파일 전체를 덮어쓰지 않는다(바깥에서 방금 고친 다른 항목이 살아남는다).
    private func mutate(_ f: (inout TodoData) -> Bool) {
        withFileLock {
            var latest: TodoData
            if FileManager.default.fileExists(atPath: url.path) {
                do {
                    latest = try readFile()
                } catch {
                    problem = "데이터 파일 형식이 깨졌어요 — 고칠 때까지 저장하지 않아요"
                    NSSound.beep()
                    return
                }
            } else {
                latest = TodoData()
            }
            guard f(&latest) else {
                if latest != data { data = latest }   // 쓸 건 없지만 최신 내용은 보여 준다
                return
            }
            let enc = JSONEncoder()
            enc.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
            do {
                try enc.encode(latest).write(to: url, options: .atomic)
                data = latest
                problem = nil
                lastStamp = stamp()
                log("저장: \(latest.items.count)개")
            } catch {
                problem = "저장 실패: \(error.localizedDescription)"
            }
        }
    }

    private func index(_ d: TodoData, _ id: String) -> Int? { d.items.firstIndex { $0.id == id } }

    /// 새 항목 추가
    func insert(_ item: TodoItem) {
        mutate { d in
            var it = item
            if it.isDone && it.done_at == nil { it.done_at = Day.now() }
            d.items.append(it)
            return true
        }
    }

    /// 편집에서 바뀐 칸만 그 항목에 적용(다른 칸·다른 항목은 파일의 최신 값 그대로)
    func apply(_ id: String, _ p: TodoPatch) {
        guard !p.isEmpty else { return }       // 열었다 닫기만 하면 쓰지 않는다
        mutate { d in
            guard let i = index(d, id) else { return false }
            var it = d.items[i]
            if let v = p.title { it.title = v }
            if let v = p.memo { it.memo = v }
            if let v = p.due { it.due = v }
            if let v = p.cat { it.cat = v }
            if let v = p.status, v != it.status {
                it.status = v
                it.done_at = (v == Status.done.rawValue) ? Day.now() : nil
            }
            guard it != d.items[i] else { return false }
            d.items[i] = it
            return true
        }
    }

    func setDone(_ id: String, _ done: Bool) {
        apply(id, TodoPatch(status: done ? Status.done.rawValue : Status.todo.rawValue))
    }

    func setStatus(_ id: String, _ s: Status) {
        apply(id, TodoPatch(status: s.rawValue))
    }

    func setDue(_ id: String, _ due: String?) {
        apply(id, TodoPatch(due: .some(due)))
    }

    func delete(_ id: String) {
        mutate { d in
            let n = d.items.count
            d.items.removeAll { $0.id == id }
            return d.items.count != n
        }
    }

    // MARK: 보기용 목록

    /// 분류 순서 + 목록에 없는 분류(손으로 넣은 것)도 뒤에 보여 준다 → 항목이 숨지 않게
    var sectionCats: [String] {
        let extra = Set(data.items.map(\.cat)).subtracting(data.categories).sorted()
        return data.categories + extra
    }

    func open(in cat: String) -> [TodoItem] {
        data.items.filter { $0.cat == cat && !$0.isDone }.sorted(by: TodoStore.order)
    }

    var openCount: Int { data.items.filter { !$0.isDone }.count }

    /// 마감이 오늘이거나 지난 것
    var urgent: [TodoItem] {
        data.items.filter { item in
            guard !item.isDone, let d = item.due else { return false }
            return d <= today
        }.sorted(by: TodoStore.order)
    }

    var recentDone: [TodoItem] {
        let cutoff = Day.offset(-7, from: today)
        return data.items
            .filter { $0.isDone && String(($0.done_at ?? "").prefix(10)) >= cutoff }
            .sorted { ($0.done_at ?? "") > ($1.done_at ?? "") }
    }

    /// 마감 빠른 순(마감 없는 건 뒤), 같으면 먼저 만든 순
    static func order(_ a: TodoItem, _ b: TodoItem) -> Bool {
        let da = a.due ?? "9999-12-31", db = b.due ?? "9999-12-31"
        return da != db ? da < db : a.created < b.created
    }
}

// MARK: - 화면 상태 (접기·펴기·글자 배율, 다음에 켤 때도 기억)

final class UIState: ObservableObject {
    static let scaleSteps: [Double] = [0.9, 1.0, 1.15, 1.3, 1.5]

    private let persist: Bool
    @Published var compact: Bool { didSet { if persist { UserDefaults.standard.set(compact, forKey: "compact") } } }
    /// 바 모드: 맨 위 한 줄(제목·개수·가장 급한 일 한 개)만 남긴다
    @Published var mini: Bool { didSet { if persist { UserDefaults.standard.set(mini, forKey: "mini") } } }
    /// 캐릭터 모드: 가장 작게 — 움직이는 캐릭터만 남고, 누르면 전체로 펼쳐진다
    @Published var pet: Bool { didSet { if persist { UserDefaults.standard.set(pet, forKey: "pet") } } }
    @Published var collapsed: Set<String> {
        didSet { if persist { UserDefaults.standard.set(Array(collapsed), forKey: "collapsedCats") } }
    }
    @Published var scale: Double { didSet { if persist { UserDefaults.standard.set(scale, forKey: "scale") } } }
    /// 모양: "round"(둥글게, 기본) / "square"(네모 · 개발자 도구)
    @Published var style: String { didSet { if persist { UserDefaults.standard.set(style, forKey: "style") } } }
    @Published var doneOpen = false
    @Published var editingKey: String? = nil     // "구역|id" — 같은 항목이 두 구역에 보여도 한 곳만 편집
    @Published var newIn: String? = nil          // 새 항목을 쓰고 있는 분류
    var requestKey: () -> Void = {}

    init(persist: Bool = true) {
        self.persist = persist
        let d = UserDefaults.standard
        compact = persist ? d.bool(forKey: "compact") : false
        mini = persist ? d.bool(forKey: "mini") : false
        pet = persist ? d.bool(forKey: "pet") : false
        collapsed = Set(persist ? (d.stringArray(forKey: "collapsedCats") ?? []) : [])
        let sv = d.double(forKey: "scale")
        scale = (persist && sv > 0) ? sv : 1.0
        style = (persist ? d.string(forKey: "style") : nil) == "square" ? "square" : "round"
    }

    /// 캐릭터를 눌렀을 때: 전체 목록으로 쫙 펼친다
    func expandFromPet() {
        compact = false
        mini = false
        pet = false
    }

    func toggle(_ cat: String) {
        if collapsed.contains(cat) { collapsed.remove(cat) } else { collapsed.insert(cat) }
    }
}

// MARK: - 작은 조각들

struct StatusChip: View {
    let status: Status
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy
    var body: some View {
        Text(status.label)
            .font(.system(size: Size.small * s, weight: .semibold))
            .padding(.horizontal, 6 * s)
            .padding(.vertical, 1.5 * s)
            .foregroundStyle(status.color)
            .background(pill(boxy).fill(status.color.opacity(0.15)))
            .fixedSize()
    }
}

struct CatTag: View {
    let text: String
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy
    var body: some View {
        Text(text)
            .font(.system(size: Size.small * s, weight: .medium))
            .padding(.horizontal, 6 * s)
            .padding(.vertical, 1.5 * s)
            .foregroundStyle(Color.primary.opacity(0.75))
            .background(pill(boxy).fill(Color.primary.opacity(0.09)))
            .fixedSize()
    }
}

struct DueBadge: View {
    let due: String?
    let today: String
    let done: Bool
    @Environment(\.uiScale) private var s

    static func describe(_ d: String, _ today: String) -> (String, Color) {
        if d < today { return ("\(Day.pretty(d)) 밀림", Palette.red) }
        if d == today { return ("오늘", Palette.orange) }
        if d == Day.offset(1, from: today) { return ("내일", Palette.blue) }
        return (Day.pretty(d), Color.primary.opacity(0.7))
    }

    var body: some View {
        if let d = due {
            let info = DueBadge.describe(d, today)
            Text(info.0)
                .font(.system(size: Size.small * s, weight: (d <= today && !done) ? .bold : .medium))
                .foregroundStyle(done ? Color.secondary : info.1)
                .fixedSize()
        }
    }
}

// MARK: - 항목 한 줄

struct ItemRow: View {
    let item: TodoItem
    let ctx: String
    let showCat: Bool
    @ObservedObject var store: TodoStore
    @ObservedObject var ui: UIState
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy

    var body: some View {
        // 「할 일」은 기본 상태라 칩을 숨기고, 하는 중·답 기다림만 칩으로 보인다(덜 어지럽게)
        let showChip = !item.isDone && (item.st == .doing || item.st == .waiting)
        HStack(alignment: .top, spacing: 8 * s) {
            Button {
                store.setDone(item.id, !item.isDone)
            } label: {
                Image(systemName: boxy ? (item.isDone ? "checkmark.square.fill" : "square")
                                       : (item.isDone ? "checkmark.circle.fill" : "circle"))
                    .font(.system(size: Size.check * s))
                    .foregroundStyle(item.isDone ? Palette.green : Color.primary.opacity(0.45))
            }
            .buttonStyle(.plain)
            .help(item.isDone ? "안 끝난 걸로 되돌리기" : "끝냄")

            VStack(alignment: .leading, spacing: 4 * s) {
                HStack(alignment: .firstTextBaseline, spacing: 6 * s) {
                    Text(item.title.isEmpty ? "(제목 없음)" : item.title)
                        .font(.system(size: Size.title * s, weight: .semibold))
                        .strikethrough(item.isDone)
                        .lineSpacing(1.5 * s)
                        .foregroundStyle(item.isDone ? Color.secondary : Color.primary)
                        .lineLimit(3)
                        .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 4 * s)
                    DueBadge(due: item.due, today: store.today, done: item.isDone)
                }
                if showCat || showChip || !item.memo.isEmpty || item.project != nil {
                    HStack(alignment: .firstTextBaseline, spacing: 5 * s) {
                        if showCat { CatTag(text: item.cat) }
                        if let p = item.project { CatTag(text: "@" + p) }
                        if showChip { StatusChip(status: item.st) }
                        if !item.memo.isEmpty {
                            Text(item.memo)
                                .font(.system(size: Size.memo * s))
                                .lineSpacing(1.5 * s)
                                .foregroundStyle(Palette.memo)
                                .lineLimit(2)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }
            }
        }
        .padding(.vertical, 7 * s)
        .padding(.horizontal, 6 * s)
        .contentShape(Rectangle())
        .overlay(alignment: .bottom) {
            Rectangle().fill(Palette.line).frame(height: 1).padding(.leading, 31 * s)
        }
        .onTapGesture {
            ui.newIn = nil
            ui.editingKey = ctx + "|" + item.id
        }
        .contextMenu {
            Button("할 일로") { store.setStatus(item.id, .todo) }
            Button("하는 중으로") { store.setStatus(item.id, .doing) }
            Button("답 기다림으로") { store.setStatus(item.id, .waiting) }
            Divider()
            Button("마감: 오늘") { store.setDue(item.id, store.today) }
            Button("마감: 내일") { store.setDue(item.id, Day.offset(1, from: store.today)) }
            Button("마감 없애기") { store.setDue(item.id, nil) }
            Divider()
            Button(item.isDone ? "안 끝난 걸로" : "끝냄") { store.setDone(item.id, !item.isDone) }
            Button("고치기") { ui.newIn = nil; ui.editingKey = ctx + "|" + item.id }
            Button("제목 복사") { Clip.copy(item.title) }
            if !item.memo.isEmpty {
                Button("제목·메모 복사") { Clip.copy(item.title + "\n" + item.memo) }
            }
            Button("삭제", role: .destructive) { store.delete(item.id) }
        }
    }
}

enum Clip {
    static func copy(_ text: String) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(text, forType: .string)
    }
}

// MARK: - 그 자리에서 고치기

struct EditRow: View {
    @State private var draft: TodoItem
    @State private var hasDue: Bool
    @State private var dueDate: Date
    @FocusState private var titleFocused: Bool
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy

    let original: TodoItem
    let isNew: Bool
    let categories: [String]
    let requestKey: () -> Void
    let onSave: (TodoItem, TodoPatch) -> Void
    let onCancel: () -> Void
    let onDelete: () -> Void

    init(item: TodoItem, isNew: Bool, categories: [String], requestKey: @escaping () -> Void,
         onSave: @escaping (TodoItem, TodoPatch) -> Void, onCancel: @escaping () -> Void, onDelete: @escaping () -> Void) {
        original = item
        _draft = State(initialValue: item)
        _hasDue = State(initialValue: item.due != nil)
        _dueDate = State(initialValue: item.due.flatMap { Day.date($0) } ?? Date())
        self.isNew = isNew
        self.categories = categories
        self.requestKey = requestKey
        self.onSave = onSave
        self.onCancel = onCancel
        self.onDelete = onDelete
    }

    private var catChoices: [String] {
        categories.contains(draft.cat) ? categories : categories + [draft.cat]
    }

    private var canSave: Bool { !draft.title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }

    private var controlSize: ControlSize { s >= 1.25 ? .large : (s <= 0.95 ? .small : .regular) }

    var body: some View {
        VStack(alignment: .leading, spacing: 7 * s) {
            TextField("할 일", text: $draft.title)
                .textFieldStyle(.roundedBorder)
                .font(.system(size: Size.title * s))
                .focused($titleFocused)
                .onSubmit(save)
            TextField("세부 메모 (줄바꿈은 ⌥↩)", text: $draft.memo, axis: .vertical)
                .textFieldStyle(.roundedBorder)
                .font(.system(size: Size.memo * s))
                .lineLimit(2...8)
            HStack(spacing: 6 * s) {
                Toggle("마감", isOn: $hasDue)
                    .toggleStyle(.checkbox)
                    .font(.system(size: Size.small * s))
                if hasDue {
                    DatePicker("", selection: $dueDate, displayedComponents: .date)
                        .labelsHidden()
                        .datePickerStyle(.field)
                    Text(Day.label.string(from: dueDate))
                        .font(.system(size: Size.small * s))
                        .foregroundStyle(Palette.memo)
                }
                Spacer(minLength: 0)
                Button("오늘") { hasDue = true; dueDate = Date() }
                    .buttonStyle(.borderless).font(.system(size: Size.small * s))
                Button("내일") {
                    hasDue = true
                    dueDate = Calendar.current.date(byAdding: .day, value: 1, to: Date()) ?? Date()
                }
                .buttonStyle(.borderless).font(.system(size: Size.small * s))
            }
            Picker("", selection: $draft.status) {
                ForEach(Status.allCases, id: \.self) { st in Text(st.label).tag(st.rawValue) }
            }
            .pickerStyle(.segmented)
            .labelsHidden()
            HStack(spacing: 6 * s) {
                Text("분류").font(.system(size: Size.small * s)).foregroundStyle(Palette.memo)
                Picker("", selection: $draft.cat) {
                    ForEach(catChoices, id: \.self) { c in Text(c).tag(c) }
                }
                .labelsHidden()
                .frame(maxWidth: 190 * s)
                Spacer(minLength: 0)
            }
            HStack(spacing: 8 * s) {
                if !isNew {
                    Button("삭제", role: .destructive, action: onDelete)
                }
                Spacer(minLength: 0)
                Button("취소", action: onCancel)
                    .keyboardShortcut(.cancelAction)
                Button("저장", action: save)
                    .keyboardShortcut(.defaultAction)
                    .disabled(!canSave)
            }
            .font(.system(size: Size.small * s))
        }
        .controlSize(controlSize)
        .padding(9 * s)
        .background(box(9 * s, boxy).fill(Color.accentColor.opacity(0.08)))
        .overlay(box(9 * s, boxy).stroke(Color.accentColor.opacity(0.4), lineWidth: 1))
        .padding(.vertical, 3 * s)
        .onAppear {
            requestKey()   // 떠 있는 창이 키보드 입력을 받게
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { titleFocused = true }
        }
    }

    private func save() {
        guard canSave else { return }
        let trim: (String) -> String = { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
        var d = draft
        d.title = trim(d.title)
        d.memo = trim(d.memo)
        d.due = hasDue ? Day.string(dueDate) : nil
        // 실제로 바뀐 칸만 — 열었다가 그대로 저장하면 아무것도 안 쓴다
        var p = TodoPatch()
        if d.title != trim(original.title) { p.title = d.title }
        if d.memo != trim(original.memo) { p.memo = d.memo }
        if d.due != original.due { p.due = .some(d.due) }
        if d.status != original.status { p.status = d.status }
        if d.cat != original.cat { p.cat = d.cat }
        onSave(d, p)
    }
}

struct RowOrEditor: View {
    let item: TodoItem
    let ctx: String
    let showCat: Bool
    @ObservedObject var store: TodoStore
    @ObservedObject var ui: UIState

    var body: some View {
        if ui.editingKey == ctx + "|" + item.id {
            EditRow(item: item, isNew: false, categories: store.data.categories, requestKey: ui.requestKey,
                    onSave: { _, patch in store.apply(item.id, patch); ui.editingKey = nil },
                    onCancel: { ui.editingKey = nil },
                    onDelete: { store.delete(item.id); ui.editingKey = nil })
        } else {
            ItemRow(item: item, ctx: ctx, showCat: showCat, store: store, ui: ui)
        }
    }
}

// MARK: - 구역

/// 「오늘·밀린 것」 — 옅은 붉은 띠로 눈에 띄게
struct UrgentBlock: View {
    @ObservedObject var store: TodoStore
    @ObservedObject var ui: UIState
    var limit: Int? = nil
    var showTitle = true
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy

    var body: some View {
        let items = store.urgent
        let shown = limit.map { Array(items.prefix($0)) } ?? items
        VStack(alignment: .leading, spacing: 0) {
            if showTitle {
                HStack(spacing: 5 * s) {
                    Image(systemName: "exclamationmark.circle.fill")
                        .font(.system(size: Size.section * s))
                        .foregroundStyle(Palette.red)
                    Text("오늘·밀린 것")
                        .font(.system(size: Size.section * s, weight: .bold))
                        .foregroundStyle(Palette.red)
                    Text("\(items.count)")
                        .font(.system(size: Size.count * s, weight: .semibold))
                        .foregroundStyle(Palette.red.opacity(0.85))
                    Spacer(minLength: 0)
                }
                .padding(.horizontal, 6 * s)
                .padding(.top, 2 * s)
                .padding(.bottom, 2 * s)
            }
            if items.isEmpty {
                Text("오늘·밀린 일 없음")
                    .font(.system(size: Size.memo * s))
                    .foregroundStyle(Palette.memo)
                    .padding(.horizontal, 8 * s)
                    .padding(.vertical, 6 * s)
            }
            ForEach(shown) { item in
                RowOrEditor(item: item, ctx: "urgent", showCat: true, store: store, ui: ui)
            }
            if items.count > shown.count {
                Button("외 \(items.count - shown.count)개 — 펴서 보기") { ui.compact = false }
                    .buttonStyle(.plain)
                    .font(.system(size: Size.small * s, weight: .medium))
                    .foregroundStyle(Palette.blue)
                    .padding(.horizontal, 8 * s)
                    .padding(.vertical, 5 * s)
            }
        }
        .padding(6 * s)
        .background(box(10 * s, boxy).fill(Palette.red.opacity(0.07)))
        .overlay(box(10 * s, boxy).stroke(Palette.red.opacity(0.22), lineWidth: 1))
    }
}

struct CategorySection: View {
    let cat: String
    @ObservedObject var store: TodoStore
    @ObservedObject var ui: UIState
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy

    var body: some View {
        let items = store.open(in: cat)
        let isOpen = !ui.collapsed.contains(cat)
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 5 * s) {
                Button {
                    ui.toggle(cat)
                } label: {
                    HStack(spacing: 6 * s) {
                        Image(systemName: "chevron.right")
                            .font(.system(size: 11 * s, weight: .bold))
                            .rotationEffect(.degrees(isOpen ? 90 : 0))
                            .frame(width: 12 * s)
                            .foregroundStyle(Color.primary.opacity(0.6))
                        Text(cat).font(.system(size: Size.section * s, weight: .bold))
                        Text("\(items.count)")
                            .font(.system(size: Size.count * s, weight: .medium))
                            .foregroundStyle(Palette.memo)
                        Spacer(minLength: 0)
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                Button {
                    ui.collapsed.remove(cat)
                    ui.editingKey = nil
                    ui.newIn = cat
                } label: {
                    Image(systemName: "plus")
                        .font(.system(size: 13 * s, weight: .bold))
                        .foregroundStyle(Color.primary.opacity(0.6))
                        .frame(width: 22 * s, height: 20 * s)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .help("\(cat)에 추가")
            }
            .padding(.horizontal, 7 * s)
            .padding(.vertical, 5 * s)
            .background(box(7 * s, boxy).fill(Palette.sectionFill))

            if isOpen {
                if ui.newIn == cat {
                    EditRow(item: TodoItem(cat: cat), isNew: true, categories: store.data.categories,
                            requestKey: ui.requestKey,
                            onSave: { newItem, _ in store.insert(newItem); ui.newIn = nil },
                            onCancel: { ui.newIn = nil },
                            onDelete: { ui.newIn = nil })
                }
                ForEach(items) { item in
                    RowOrEditor(item: item, ctx: cat, showCat: false, store: store, ui: ui)
                }
                if items.isEmpty && ui.newIn != cat {
                    Text("비어 있음 — + 로 추가")
                        .font(.system(size: Size.small * s))
                        .foregroundStyle(Color.primary.opacity(0.45))
                        .padding(.leading, 31 * s)
                        .padding(.vertical, 5 * s)
                }
            }
        }
    }
}

struct DoneSection: View {
    @ObservedObject var store: TodoStore
    @ObservedObject var ui: UIState
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy

    var body: some View {
        let done = store.recentDone
        VStack(alignment: .leading, spacing: 0) {
            Button {
                ui.doneOpen.toggle()
            } label: {
                HStack(spacing: 6 * s) {
                    Image(systemName: "chevron.right")
                        .font(.system(size: 11 * s, weight: .bold))
                        .rotationEffect(.degrees(ui.doneOpen ? 90 : 0))
                        .frame(width: 12 * s)
                        .foregroundStyle(Color.primary.opacity(0.6))
                    Text("끝낸 것 (최근 7일)")
                        .font(.system(size: Size.section * s, weight: .bold))
                        .foregroundStyle(Palette.memo)
                    Text("\(done.count)")
                        .font(.system(size: Size.count * s, weight: .medium))
                        .foregroundStyle(Palette.memo)
                    Spacer(minLength: 0)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .padding(.horizontal, 7 * s)
            .padding(.vertical, 5 * s)
            .background(box(7 * s, boxy).fill(Palette.sectionFill))
            if ui.doneOpen {
                ForEach(done) { item in
                    RowOrEditor(item: item, ctx: "done", showCat: true, store: store, ui: ui)
                }
            }
        }
    }
}

struct FullList: View {
    @ObservedObject var store: TodoStore
    @ObservedObject var ui: UIState
    @Environment(\.uiScale) private var s

    var body: some View {
        VStack(alignment: .leading, spacing: 10 * s) {
            UrgentBlock(store: store, ui: ui)
            ForEach(store.sectionCats, id: \.self) { cat in
                CategorySection(cat: cat, store: store, ui: ui)
            }
            DoneSection(store: store, ui: ui)
        }
    }
}

struct Header: View {
    @ObservedObject var store: TodoStore
    @ObservedObject var ui: UIState
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy

    private func iconButton(_ name: String, _ help: String, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: name)
                .font(.system(size: 12 * s, weight: .bold))
                .foregroundStyle(Color.primary.opacity(0.6))
                .frame(width: 20 * s, height: 18 * s)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(help)
    }

    var body: some View {
        let urgentCount = store.urgent.count
        HStack(spacing: 7 * s) {
            Text("할일").font(.system(size: Size.headerTitle * s, weight: .heavy))
            Text(Day.pretty(store.today))
                .font(.system(size: Size.headerDate * s, weight: .medium))
                .foregroundStyle(Palette.memo)
                .layoutPriority(1)
            if ui.mini, let top = store.urgent.first {
                // 바 모드: 가장 급한 일 하나만 한 줄로
                Text(top.title)
                    .font(.system(size: Size.memo * s, weight: .semibold))
                    .foregroundStyle(Palette.red)
                    .lineLimit(1)
                    .truncationMode(.tail)
                    .help(store.urgent.map { "· " + $0.title }.joined(separator: "\n"))
            }
            Spacer(minLength: 0)
            if urgentCount > 0 {
                Text(ui.mini ? "\(urgentCount)" : "오늘·밀림 \(urgentCount)")
                    .font(.system(size: Size.small * s, weight: .bold))
                    .padding(.horizontal, 7 * s)
                    .padding(.vertical, 2 * s)
                    .foregroundStyle(Palette.red)
                    .background(pill(boxy).fill(Palette.red.opacity(0.13)))
                    .fixedSize()
            }
            if !ui.mini {
                Text("전체 \(store.openCount)")
                    .font(.system(size: Size.small * s, weight: .medium))
                    .foregroundStyle(Palette.memo)
                    .fixedSize()
                iconButton(ui.compact ? "chevron.down" : "chevron.up",
                           ui.compact ? "펴기 (전체 보기)" : "접기 (오늘·밀린 것만)") { ui.compact.toggle() }
                iconButton("minus", "바로 줄이기 (맨 위 한 줄만)") { ui.mini = true }
            } else {
                iconButton("rectangle.expand.vertical", "바 펴기") { ui.mini = false }
                iconButton("minus", "더 줄이기 (캐릭터만)") { ui.pet = true }
            }
        }
        .padding(.horizontal, 14 * s)
        .padding(.top, (ui.mini ? 8 : 11) * s)
        .padding(.bottom, (ui.mini ? 8 : 9) * s)
        .contentShape(Rectangle())
        .onTapGesture(count: 2) { if ui.mini { ui.mini = false } }
    }
}

/// 캐릭터 모드의 친구 — 숨 쉬듯 통통 뛰고, 눈을 깜빡이고, 두리번거린다.
/// 급한 일이 있으면 빨간 숫자를 달고 조금 더 바쁘게 움직이고, 없으면 눈웃음을 짓는다. (직접 그린 그림, 외부 이미지 없음)
struct Buddy: View {
    let urgent: Int
    var phase: Double? = nil     // 그림 저장·시험용: 시각을 고정
    @Environment(\.uiScale) private var s
    @Environment(\.boxy) private var boxy

    /// 「네모(개발자 도구)」 캐릭터: 예전 윈도우(Tk smooth) 모양과 같은 곡선 — 모서리가 r/2 만큼만 2차 곡선으로 둥글다.
    /// 윈도우 tk_smooth_points 와 같은 공식(변의 가운데점을 지나고 꼭짓점을 조절점으로)
    static func tkShape(_ rc: CGRect, _ r0: CGFloat) -> Path {
        let r = min(r0, rc.width / 2, rc.height / 2), h = r / 2
        var p = Path()
        p.move(to: CGPoint(x: rc.minX + h, y: rc.minY))
        p.addLine(to: CGPoint(x: rc.maxX - h, y: rc.minY))
        p.addQuadCurve(to: CGPoint(x: rc.maxX, y: rc.minY + h), control: CGPoint(x: rc.maxX, y: rc.minY))
        p.addLine(to: CGPoint(x: rc.maxX, y: rc.maxY - h))
        p.addQuadCurve(to: CGPoint(x: rc.maxX - h, y: rc.maxY), control: CGPoint(x: rc.maxX, y: rc.maxY))
        p.addLine(to: CGPoint(x: rc.minX + h, y: rc.maxY))
        p.addQuadCurve(to: CGPoint(x: rc.minX, y: rc.maxY - h), control: CGPoint(x: rc.minX, y: rc.maxY))
        p.addLine(to: CGPoint(x: rc.minX, y: rc.minY + h))
        p.addQuadCurve(to: CGPoint(x: rc.minX + h, y: rc.minY), control: CGPoint(x: rc.minX, y: rc.minY))
        p.closeSubpath()
        return p
    }

    private func shape(_ rc: CGRect, _ r: CGFloat) -> Path {
        boxy ? Buddy.tkShape(rc, r) : Path(roundedRect: rc, cornerRadius: r)
    }

    var body: some View {
        Group {
            if let p = phase {
                figure(p)
            } else {
                TimelineView(.animation(minimumInterval: 1.0 / 24)) { ctx in
                    figure(ctx.date.timeIntervalSinceReferenceDate)
                }
            }
        }
        .overlay(alignment: .topTrailing) {
            if urgent > 0 {
                Text("\(urgent)")
                    .font(.system(size: 11 * s, weight: .heavy))
                    .foregroundStyle(.white)
                    .padding(.horizontal, 5 * s)
                    .frame(minWidth: 18 * s, minHeight: 18 * s)
                    .background(pill(boxy).fill(Color(red: 0.86, green: 0.16, blue: 0.16)))
                    .overlay(pill(boxy).stroke(.white, lineWidth: 1.5))
                    .padding(3 * s)
            }
        }
    }

    private func figure(_ t: Double) -> some View {
        Canvas { g, size in
            let u = min(size.width, size.height) / 76       // 76pt 기준으로 그린다
            let busy = urgent > 0
            let speed = busy ? 3.4 : 2.2
            let hop = sin(t * speed)                        // -1…1
            let lift = max(0, hop) * 4.5 * u                // 위로 통통
            let squash = 1 - max(0, -hop) * 0.07            // 내려앉을 때 살짝 납작
            let cx = size.width / 2
            let ground = size.height - 9 * u
            let bw = 46 * u / squash, bh = 40 * u * squash
            let top = ground - 7 * u - bh - lift
            let bodyRect = CGRect(x: cx - bw / 2, y: top, width: bw, height: bh)
            let skin = Color(red: 0.85, green: 0.47, blue: 0.34)
            let dark = Color(red: 0.16, green: 0.12, blue: 0.11)

            // 바닥 그림자(뛰면 작아진다)
            let sw = (34 - lift / u * 1.6) * u
            g.fill(Path(ellipseIn: CGRect(x: cx - sw / 2, y: ground - 2 * u, width: sw, height: 5 * u)),
                   with: .color(.black.opacity(0.18)))
            // 발 두 개(번갈아 까딱)
            for (i, dx) in [-10.0, 10.0].enumerated() {
                let k = sin(t * speed + (i == 0 ? 0 : .pi)) * 1.6 * u
                g.fill(shape(CGRect(x: cx + dx * u - 5 * u, y: ground - 8 * u - lift * 0.5 + k,
                                    width: 10 * u, height: 8 * u), 3.5 * u),
                       with: .color(skin.opacity(0.92)))
            }
            // 팔(몸 옆에서 흔들)
            for dx in [-1.0, 1.0] {
                let wave = sin(t * speed * 1.0 + (dx > 0 ? 0.8 : 0)) * 3 * u
                g.fill(shape(CGRect(x: cx + dx * (bw / 2 + 1 * u) - 4 * u, y: top + bh * 0.48 + wave,
                                    width: 8 * u, height: 12 * u), 4 * u),
                       with: .color(skin))
            }
            // 몸
            g.fill(shape(bodyRect, 15 * u), with: .color(skin))
            if !boxy {   // 은은한 윗빛 — 네모 모양은 평평하게(윈도우와 같게)
                g.fill(Path(roundedRect: bodyRect.insetBy(dx: 6 * u, dy: 5 * u).offsetBy(dx: -3 * u, dy: -3 * u),
                            cornerRadius: 10 * u), with: .color(.white.opacity(0.10)))
            }
            // 눈: 3.7초마다 깜빡, 천천히 좌우를 본다
            let blink = t.truncatingRemainder(dividingBy: 3.7) < 0.14
            let look = sin(t * 0.6) * 2.4 * u
            let ey = top + bh * 0.42
            for dx in [-9.0, 9.0] {
                let ex = cx + dx * u + look
                if busy || blink {
                    let h = blink ? 1.6 * u : 9 * u
                    g.fill(Path(roundedRect: CGRect(x: ex - 3 * u, y: ey - h / 2, width: 6 * u, height: h),
                                cornerRadius: min(3 * u, h / 2)), with: .color(dark))
                } else {   // 급한 일 없음 → 눈웃음(∩)
                    var p = Path()
                    p.addArc(center: CGPoint(x: ex, y: ey + 2 * u), radius: 4 * u,
                             startAngle: .degrees(200), endAngle: .degrees(340), clockwise: false)
                    g.stroke(p, with: .color(dark), style: StrokeStyle(lineWidth: 2.6 * u, lineCap: .round))
                }
            }
            // 볼
            for dx in [-16.0, 16.0] {
                g.fill(Path(ellipseIn: CGRect(x: cx + dx * u - 3.5 * u + look * 0.5, y: ey + 6 * u, width: 7 * u, height: 4 * u)),
                       with: .color(Color(red: 1, green: 0.62, blue: 0.55).opacity(0.75)))
            }
        }
    }
}

struct RootView: View {
    @ObservedObject var store: TodoStore
    @ObservedObject var ui: UIState
    var snapshot = false

    var body: some View {
        let s = CGFloat(ui.scale)
        if ui.pet {
            Buddy(urgent: store.urgent.count)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .contentShape(Rectangle())
                .onTapGesture { ui.expandFromPet() }
                .help(store.urgent.isEmpty ? "눌러서 펴기"
                      : store.urgent.map { "· " + $0.title }.joined(separator: "\n"))
                .ignoresSafeArea()
                .environment(\.uiScale, s)
                .environment(\.boxy, ui.style == "square")
        } else {
            panelBody(s)
        }
    }

    private func panelBody(_ s: CGFloat) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Header(store: store, ui: ui)
            if let p = store.problem {
                Text(p)
                    .font(.system(size: Size.small * s, weight: .semibold))
                    .foregroundStyle(Palette.red)
                    .padding(.horizontal, 14 * s)
                    .padding(.bottom, 5 * s)
            }
            if ui.mini {
                EmptyView()
            } else {
            Divider()
            if ui.compact {
                UrgentBlock(store: store, ui: ui, limit: 8, showTitle: false)
                    .padding(.horizontal, 9 * s)
                    .padding(.vertical, 8 * s)
            } else if snapshot {
                FullList(store: store, ui: ui)
                    .padding(.horizontal, 9 * s)
                    .padding(.vertical, 9 * s)
            } else {
                ScrollView(.vertical, showsIndicators: true) {
                    FullList(store: store, ui: ui)
                        .padding(.horizontal, 9 * s)
                        .padding(.vertical, 9 * s)
                }
                .frame(maxHeight: .infinity)
            }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: (ui.compact || ui.mini || snapshot) ? nil : .infinity, alignment: .topLeading)
        .background(Palette.background)
        .ignoresSafeArea()
        .environment(\.uiScale, s)
        .environment(\.boxy, ui.style == "square")
    }
}

// MARK: - 로그인 때 자동 실행 (LaunchAgent)

enum LoginItem {
    static let label = "io.github.lie-0022.cltodo"
    static var plistURL: URL {
        URL(fileURLWithPath: NSHomeDirectory()).appendingPathComponent("Library/LaunchAgents/\(label).plist")
    }
    static var isOn: Bool { FileManager.default.fileExists(atPath: plistURL.path) }
    static var domain: String { "gui/\(getuid())" }

    static func plistData() -> Data? {
        let exe = Bundle.main.executablePath ?? CommandLine.arguments[0]
        let dict: [String: Any] = [
            "Label": label,
            "ProgramArguments": [exe],
            "RunAtLoad": true,
            // 메뉴로 끄면(정상 종료) 다시 안 켜지고, 비정상으로 죽었을 때만 다시 켠다
            "KeepAlive": ["SuccessfulExit": false],
            "ProcessType": "Interactive",
            "LimitLoadToSessionType": "Aqua",
        ]
        return try? PropertyListSerialization.data(fromPropertyList: dict, format: .xml, options: 0)
    }

    @discardableResult
    static func launchctl(_ args: [String]) -> Int32 {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/launchctl")
        p.arguments = args
        p.standardOutput = FileHandle.nullDevice
        p.standardError = FileHandle.nullDevice
        do {
            try p.run()
            p.waitUntilExit()
            return p.terminationStatus
        } catch {
            return -1
        }
    }

    static func turnOn() -> Bool {
        guard let d = plistData() else { return false }
        try? FileManager.default.createDirectory(at: plistURL.deletingLastPathComponent(), withIntermediateDirectories: true)
        do { try d.write(to: plistURL, options: .atomic) } catch { return false }
        launchctl(["enable", "\(domain)/\(label)"])
        launchctl(["bootstrap", domain, plistURL.path])   // 이미 올라가 있으면 실패해도 괜찮다(다음 로그인에 켜짐)
        return true
    }

    static func turnOff() {
        try? FileManager.default.removeItem(at: plistURL)
        // 지금 떠 있는 이 위젯이 그 작업(launchd)으로 켜진 거라면 bootout 하는 순간 위젯이 꺼진다
        // → 그땐 파일만 지운다(이번 로그인 동안만 남고, 다음 로그인부터 안 켜짐)
        if ProcessInfo.processInfo.environment["XPC_SERVICE_NAME"] != label {
            launchctl(["bootout", "\(domain)/\(label)"])
        }
    }
}

// MARK: - 창

final class TodoPanel: NSPanel {
    override var canBecomeKey: Bool { true }    // 글을 쓰고 ⌘= 같은 단축키를 받게
    override var canBecomeMain: Bool { false }

    /// 기본 동작은 처음 만들어진 화면(노트북) 안으로 창을 밀어 넣어서, 바깥 모니터에 두었던 위치가 사라진다.
    /// 어느 화면에든 걸쳐 있으면 그대로 두고, 어디에도 없을 때(모니터를 뺐을 때)만 화면 안으로 옮긴다.
    override func constrainFrameRect(_ frameRect: NSRect, to screen: NSScreen?) -> NSRect {
        if NSScreen.screens.contains(where: { $0.visibleFrame.intersects(frameRect) }) { return frameRect }
        return super.constrainFrameRect(frameRect, to: screen ?? NSScreen.main)
    }
}

/// 창 크기 기록(사용자 12/8 「쓰는 것에 디버그 로그를 달아 둬, 문제 생기면 알려 줄게」).
/// ~/Library/Application Support/ClTodo/debug.log, 1MB 넘으면 앞쪽을 버리고 새로 쓴다. 시험 모드에서는 안 씀.
enum DebugLog {
    static var enabled = true
    static let url = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("ClTodo/debug.log")
    private static let fmt: DateFormatter = { let f = DateFormatter(); f.dateFormat = "MM-dd HH:mm:ss.SSS"; return f }()
    static func write(_ msg: String) {
        guard enabled else { return }
        let line = "\(fmt.string(from: Date())) \(msg)\n"
        let fm = FileManager.default
        if let a = try? fm.attributesOfItem(atPath: url.path), let n = a[.size] as? NSNumber, n.intValue > 1_000_000 {
            try? fm.removeItem(at: url)
        }
        if let h = try? FileHandle(forWritingTo: url) {
            h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); try? h.close()
        } else {
            try? line.data(using: .utf8)!.write(to: url)
        }
    }
}

let showNotification = Notification.Name("io.github.lie-0022.cltodo.show")

final class AppController: NSObject, NSApplicationDelegate, NSWindowDelegate, NSMenuDelegate {
    let store: TodoStore
    let ui: UIState
    let testMode: Bool
    var panel: TodoPanel!
    var hosting: NSHostingView<RootView>!
    var backdrop: NSVisualEffectView!              // 캐릭터 모드에서는 숨겨 창을 투명하게 한다
    private var prePetWidth = CGFloat(UserDefaults.standard.double(forKey: "prePetWidth"))
    /// 창이 지금 캐릭터 크기인지(다음에 켤 때도 기억 — 켜자마자 펼쳐야 하는지 알려고)
    private var petSized = UserDefaults.standard.bool(forKey: "petSized") {
        didSet { if !testMode { UserDefaults.standard.set(petSized, forKey: "petSized") } }
    }
    var measurer: NSHostingController<RootView>!   // 접힘 모드 높이 재기용(창에 안 붙임)
    var statusItem: NSStatusItem!
    private var bag = Set<AnyCancellable>()
    private var keyMonitor: Any?
    private var opacity: Double = (UserDefaults.standard.object(forKey: "opacity") as? Double) ?? 1.0
    private var expandedHeight = CGFloat(UserDefaults.standard.double(forKey: "expandedHeight"))
    private var frameName: String { testMode ? "ClTodoPanel-test" : "ClTodoPanel" }
    private static let layoutVersion = 3   // 2·3: 글씨를 키우면서 기본 폭 320→360 (3: 순서 고친 뒤 한 번 더 적용)

    init(store: TodoStore, testMode: Bool) {
        self.store = store
        self.testMode = testMode
        self.ui = UIState(persist: !testMode)
        super.init()
        DebugLog.enabled = !testMode
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildPanel()
        buildStatusItem()
        store.startWatching()

        // 데이터·화면 상태가 바뀌면 메뉴바 숫자와 (접힘이면) 창 높이를 맞춘다
        store.objectWillChange
            .merge(with: ui.objectWillChange)
            .receive(on: RunLoop.main)
            .sink { [weak self] _ in self?.refresh() }
            .store(in: &bag)
        ui.$compact
            .dropFirst()
            .removeDuplicates()
            .receive(on: RunLoop.main)
            .sink { [weak self] _ in self?.applyMode() }
            .store(in: &bag)
        ui.$mini
            .dropFirst()
            .removeDuplicates()
            .receive(on: RunLoop.main)
            .sink { [weak self] _ in self?.applyMode() }
            .store(in: &bag)
        ui.$pet
            .dropFirst()
            .removeDuplicates()
            .receive(on: RunLoop.main)
            .sink { [weak self] _ in self?.applyMode() }
            .store(in: &bag)

        // 위젯이 앞(키 창)일 때 ⌘= ⌘- ⌘0 으로 글자 크기
        keyMonitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] e in
            guard let self, e.modifierFlags.intersection(.deviceIndependentFlagsMask).contains(.command) else { return e }
            switch e.charactersIgnoringModifiers {
            case "=", "+": self.stepScale(+1); return nil
            case "-", "_": self.stepScale(-1); return nil
            case "0": self.setScale(1.0); return nil
            default: break
            }
            // 메뉴 막대가 없는 앱이라 ⌘C ⌘V ⌘X ⌘A ⌘Z 가 저절로 안 먹는다 → 글 쓰는 칸으로 직접 보낸다
            let shift = e.modifierFlags.contains(.shift)
            let action: Selector?
            switch e.charactersIgnoringModifiers?.lowercased() {
            case "c": action = #selector(NSText.copy(_:))
            case "v": action = #selector(NSText.paste(_:))
            case "x": action = #selector(NSText.cut(_:))
            case "a": action = #selector(NSText.selectAll(_:))
            case "z": action = Selector((shift ? "redo:" : "undo:"))
            default: action = nil
            }
            if let action, NSApp.sendAction(action, to: nil, from: nil) { return nil }
            return e
        }

        // 두 번째로 켜진 것(open·로그인 자동 실행이 겹칠 때)이 보내는 「보여 줘」 신호
        DistributedNotificationCenter.default().addObserver(forName: showNotification, object: nil, queue: .main) {
            [weak self] _ in self?.panel.orderFrontRegardless()
        }

        applyMode()
        refresh()
        panel.orderFrontRegardless()
        if testMode { selfTest() }
    }

    private func buildPanel() {
        let s = CGFloat(ui.scale)
        let p = TodoPanel(contentRect: NSRect(x: 0, y: 0, width: Size.defaultWidth * s, height: 560),
                          styleMask: [.nonactivatingPanel, .titled, .resizable, .fullSizeContentView],
                          backing: .buffered, defer: false)
        p.title = "클투두"
        p.isFloatingPanel = true
        p.level = .floating                       // 다른 앱 창보다 늘 위
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary, .ignoresCycle]
        p.hidesOnDeactivate = false               // 다른 앱으로 넘어가도 그대로
        p.becomesKeyOnlyIfNeeded = false          // 위젯을 누르면 키 창이 돼서 ⌘= ⌘- ⌘0 이 먹는다(앱 전환은 안 함)
        p.isReleasedWhenClosed = false
        p.titleVisibility = .hidden
        p.titlebarAppearsTransparent = true
        p.isMovableByWindowBackground = true
        p.standardWindowButton(.closeButton)?.isHidden = true
        p.standardWindowButton(.miniaturizeButton)?.isHidden = true
        p.standardWindowButton(.zoomButton)?.isHidden = true
        // 캐릭터 크기로 저장된 창을 되살릴 때 최소 크기에 걸려 늘어나지 않게
        p.minSize = (petSized && !testMode) ? NSSize(width: 40, height: 40) : NSSize(width: Size.minWidth * s, height: 80)
        p.delegate = self

        let fx = NSVisualEffectView()
        fx.material = .windowBackground
        fx.blendingMode = .behindWindow
        fx.state = .active
        let host = NSHostingView(rootView: RootView(store: store, ui: ui))
        host.sizingOptions = []                   // 창 크기는 직접 정한다(가장자리 끌어 자유롭게)
        host.translatesAutoresizingMaskIntoConstraints = false
        let box = NSView()
        fx.translatesAutoresizingMaskIntoConstraints = false
        box.addSubview(fx)
        box.addSubview(host)
        for v in [fx, host] as [NSView] {
            NSLayoutConstraint.activate([
                v.leadingAnchor.constraint(equalTo: box.leadingAnchor),
                v.trailingAnchor.constraint(equalTo: box.trailingAnchor),
                v.topAnchor.constraint(equalTo: box.topAnchor),
                v.bottomAnchor.constraint(equalTo: box.bottomAnchor),
            ])
        }
        p.contentView = box
        backdrop = fx
        p.alphaValue = opacity

        panel = p
        hosting = host
        measurer = NSHostingController(rootView: RootView(store: store, ui: ui))

        // 자동 저장 이름을 먼저 붙여야 한다(나중에 붙이면 저장돼 있던 옛 크기로 되돌아감)
        let d = UserDefaults.standard
        if ProcessInfo.processInfo.environment["CLTODO_DEBUG"] != nil {
            for sc in NSScreen.screens {
                FileHandle.standardError.write("[클투두] 화면 \(sc.localizedName) frame \(sc.frame) visible \(sc.visibleFrame)\n".data(using: .utf8)!)
            }
            FileHandle.standardError.write("[클투두] 저장된 위치: \(d.string(forKey: "NSWindow Frame \(frameName)") ?? "없음")\n".data(using: .utf8)!)
        }
        let restored = p.setFrameUsingName(frameName)
        if ProcessInfo.processInfo.environment["CLTODO_DEBUG"] != nil {
            FileHandle.standardError.write("[클투두] 복원 \(restored) → \(p.frame) 화면 \(p.screen?.localizedName ?? "?")\n".data(using: .utf8)!)
        }
        p.setFrameAutosaveName(frameName)
        if !restored || (!testMode && d.integer(forKey: "layoutVersion") < AppController.layoutVersion) {
            placeDefault()
            if !testMode { d.set(AppController.layoutVersion, forKey: "layoutVersion") }
        }
        ui.requestKey = { [weak p] in p?.makeKey() }
    }

    /// 지금 창이 있는 화면(없으면 주 화면)의 오른쪽 위
    private func placeDefault() {
        guard let sc = (panel.screen ?? NSScreen.main ?? NSScreen.screens.first)?.visibleFrame else { return }
        let s = CGFloat(ui.scale)
        let w = min(Size.defaultWidth * s, sc.width - 24)
        let h = min(600, sc.height - 40)
        panel.setFrame(NSRect(x: sc.maxX - w - 12, y: sc.maxY - h - 8, width: w, height: h), display: true)
    }

    private func buildStatusItem() {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let b = statusItem.button {
            let img = NSImage(systemSymbolName: "checklist", accessibilityDescription: "할일")
            img?.isTemplate = true
            b.image = img
            b.imagePosition = .imageLeading
        }
        let m = NSMenu()
        m.delegate = self
        statusItem.menu = m
    }

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        menu.addItem(menuItem(panel.isVisible ? "위젯 숨기기" : "위젯 보이기", #selector(toggleVisible)))
        menu.addItem(menuItem(ui.compact ? "펴기 (전체 보기)" : "접기 (오늘·밀린 것만)", #selector(toggleCompact)))
        menu.addItem(menuItem(ui.mini ? "바 펴기" : "바로 줄이기 (맨 위 한 줄만)", #selector(toggleMini)))
        menu.addItem(menuItem(ui.pet ? "캐릭터 펴기 (전체 보기)" : "캐릭터로 줄이기 (가장 작게)", #selector(togglePet)))

        let fs = NSMenuItem(title: "글자 크기 (⌘= ⌘- ⌘0)", action: nil, keyEquivalent: "")
        let fsSub = NSMenu()
        for v in UIState.scaleSteps {
            let it = menuItem("\(Int((v * 100).rounded()))%", #selector(chooseScale(_:)))
            it.representedObject = v
            it.state = abs(v - ui.scale) < 0.01 ? .on : .off
            fsSub.addItem(it)
        }
        fs.submenu = fsSub
        menu.addItem(fs)

        let op = NSMenuItem(title: "투명도", action: nil, keyEquivalent: "")
        let opSub = NSMenu()
        for v in [1.0, 0.85, 0.7] {
            let it = menuItem("\(Int(v * 100))%", #selector(setOpacity(_:)))
            it.representedObject = v
            it.state = abs(v - opacity) < 0.01 ? .on : .off
            opSub.addItem(it)
        }
        op.submenu = opSub
        menu.addItem(op)

        let st = NSMenuItem(title: "모양", action: nil, keyEquivalent: "")
        let stSub = NSMenu()
        for (v, label) in [("round", "둥글게 (기본)"), ("square", "네모 (개발자 도구)")] {
            let it = menuItem(label, #selector(chooseStyle(_:)))
            it.representedObject = v
            it.state = ui.style == v ? .on : .off
            stSub.addItem(it)
        }
        st.submenu = stSub
        menu.addItem(st)

        menu.addItem(menuItem("위치 처음으로", #selector(resetPosition)))
        menu.addItem(menuItem("데이터 파일 보기", #selector(openDataFolder)))
        menu.addItem(.separator())
        let login = menuItem("로그인 때 자동 실행", #selector(toggleLogin))
        login.state = LoginItem.isOn ? .on : .off
        menu.addItem(login)
        menu.addItem(.separator())
        menu.addItem(menuItem("클투두 종료", #selector(quit)))
    }

    private func menuItem(_ title: String, _ sel: Selector) -> NSMenuItem {
        let i = NSMenuItem(title: title, action: sel, keyEquivalent: "")
        i.target = self
        return i
    }

    @objc private func toggleVisible() {
        if panel.isVisible { panel.orderOut(nil) } else { panel.orderFrontRegardless() }
    }
    @objc private func toggleCompact() { if ui.pet { ui.pet = false }; ui.compact.toggle() }
    @objc private func toggleMini() { if ui.pet { ui.pet = false }; ui.mini.toggle() }
    @objc private func togglePet() { if ui.pet { ui.expandFromPet() } else { ui.pet = true } }
    @objc private func chooseScale(_ sender: NSMenuItem) {
        if let v = sender.representedObject as? Double { setScale(v) }
    }
    /// 모양: 둥글게 / 네모(개발자 도구) — 윈도우 App.set_style 과 같은 설정
    @objc private func chooseStyle(_ sender: NSMenuItem) {
        if let v = sender.representedObject as? String { ui.style = v }
    }
    @objc private func setOpacity(_ sender: NSMenuItem) {
        guard let v = sender.representedObject as? Double else { return }
        opacity = v
        panel.alphaValue = v
        UserDefaults.standard.set(v, forKey: "opacity")
    }
    @objc private func resetPosition() {
        placeDefault()
        applyMode()
        panel.orderFrontRegardless()
    }
    @objc private func openDataFolder() { NSWorkspace.shared.activateFileViewerSelecting([store.url]) }
    @objc private func toggleLogin() {
        if LoginItem.isOn { LoginItem.turnOff() } else { _ = LoginItem.turnOn() }
    }
    @objc private func quit() { NSApp.terminate(nil) }

    // MARK: 글자 배율

    private func stepScale(_ dir: Int) {
        let steps = UIState.scaleSteps
        let cur = steps.firstIndex { abs($0 - ui.scale) < 0.01 } ?? (steps.firstIndex(of: 1.0) ?? 1)
        let next = max(0, min(steps.count - 1, cur + dir))
        setScale(steps[next])
    }

    private func setScale(_ v: Double) {
        let old = ui.scale
        guard abs(old - v) > 0.001 else { return }
        ui.scale = v
        if ui.pet {   // 캐릭터 모드: 캐릭터 크기만 바뀐다. 펼칠 폭은 같은 비율로 기억
            prePetWidth *= CGFloat(v / old)
            applyMode()
            return
        }
        panel.minSize = NSSize(width: Size.minWidth * CGFloat(v), height: ui.mini ? 24 : 80)
        // 창도 같은 비율로 키운다. 화면 오른쪽에 붙어 있으면 오른쪽 위 기준, 아니면 왼쪽 위 기준
        let factor = CGFloat(v / old)
        var f = panel.frame
        let sc = (panel.screen ?? NSScreen.main)?.visibleFrame ?? f
        let anchorRight = f.midX > sc.midX
        let right = f.maxX, top = f.maxY
        f.size.width = min(max(f.width * factor, Size.minWidth * CGFloat(v)), sc.width)
        if !fitsContent { f.size.height = min(max(f.height * factor, 120), sc.height) }
        f.origin.x = anchorRight ? right - f.width : f.origin.x
        f.origin.y = top - f.height
        panel.setFrame(f, display: true, animate: false)
        if !fitsContent {
            expandedHeight = f.height
            if !testMode { UserDefaults.standard.set(Double(expandedHeight), forKey: "expandedHeight") }
        }
        refresh()
    }

    // MARK: 창 높이

    /// 접힘·바 모드는 창 높이를 내용에 맞춘다
    private var fitsContent: Bool { (ui.compact || ui.mini) && !ui.pet }

    private var screenFrame: NSRect {
        (panel.screen ?? NSScreen.main)?.visibleFrame ?? panel.frame
    }

    /// 캐릭터 모드는 창 틀·배경·그림자를 없애 캐릭터만 떠 있게 한다
    private func setPetChrome(_ on: Bool) {
        backdrop.isHidden = on
        panel.isOpaque = !on
        panel.backgroundColor = on ? .clear : .windowBackgroundColor
        panel.hasShadow = !on
        panel.invalidateShadow()
    }

    private func refresh() {
        let n = store.urgent.count
        statusItem?.button?.title = n > 0 ? " \(n)" : ""
        if fitsContent { fitCompactSoon() }
    }

    private func applyMode() {
        DebugLog.write("모드 바꿈 compact=\(ui.compact) mini=\(ui.mini) pet=\(ui.pet) petSized=\(petSized) 창=\(Int(panel.frame.width))x\(Int(panel.frame.height))")
        let s = CGFloat(ui.scale)
        let sc = screenFrame
        let f = panel.frame
        let anchorRight = f.midX > sc.midX          // 화면 오른쪽에 있으면 오른쪽 위 모서리를 붙잡고 줄이고 편다
        if ui.pet {
            let side = Size.pet * s
            let entering = !petSized
            if entering {                           // 펼친 상태에서 들어옴 → 돌아올 폭을 기억
                prePetWidth = f.width
                if !testMode { UserDefaults.standard.set(Double(prePetWidth), forKey: "prePetWidth") }
            }
            panel.minSize = NSSize(width: 40, height: 40)
            panel.setFrame(NSRect(x: anchorRight ? f.maxX - side : f.minX, y: f.maxY - side, width: side, height: side),
                           display: true, animate: !testMode && entering)
            petSized = true
            setPetChrome(true)
            return
        }
        setPetChrome(false)
        panel.minSize = NSSize(width: Size.minWidth * s, height: ui.mini ? 24 : 80)
        if petSized {                               // 캐릭터에서 나옴 → 쫙 펼친다
            petSized = false
            let w = min(prePetWidth >= Size.minWidth * s ? prePetWidth : Size.defaultWidth * s, sc.width)
            let h = min(fitsContent ? max(f.height, 60) : (expandedHeight >= 160 ? expandedHeight : 600), sc.height)
            var nf = NSRect(x: anchorRight ? f.maxX - w : f.minX, y: f.maxY - h, width: w, height: h)
            nf.origin.x = max(sc.minX, min(nf.origin.x, sc.maxX - w))
            nf.origin.y = max(sc.minY, min(nf.origin.y, sc.maxY - h))
            panel.setFrame(nf, display: true, animate: !testMode)
        }
        if fitsContent {
            fitCompactSoon()
        } else {
            setHeightKeepingTop(expandedHeight >= 160 ? expandedHeight : 600)
        }
    }

    private func setHeightKeepingTop(_ h: CGFloat) {
        var f = panel.frame
        let top = f.maxY
        f.size.height = h
        f.origin.y = top - h
        panel.setFrame(f, display: true, animate: false)
    }

    private func fitCompactSoon() {
        // SwiftUI가 새 내용으로 그린 다음에 재야 높이가 맞는다
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { [weak self] in self?.fitCompact() }
    }

    private var fitRetries = 0

    private func fitCompact() {
        guard fitsContent, let measurer = measurer, let panel = panel else { return }
        // 재는 쪽(창에 안 붙은 화면)이 아직 바꾸기 전 전체 목록을 들고 있을 때가 있다. 전체 목록은 높이가
        // 정해지지 않아(스크롤) 주는 만큼 다 차지하므로 화면 85%로 쭉 늘어났다(사용자 12/8 「바로 줄이기 누르면 한 번씩 길어짐」).
        // → 잴 때마다 지금 상태로 새로 그리게 하고, 두 높이로 재 봐서 결과가 다르면(높이가 안 정해진 화면) 적용하지 않고 잠깐 뒤 다시 잰다.
        measurer.rootView = RootView(store: store, ui: ui)
        let w = panel.frame.width
        let size = measurer.sizeThatFits(in: CGSize(width: w, height: 4000))
        let probe = measurer.sizeThatFits(in: CGSize(width: w, height: 3000))
        if abs(size.height - probe.height) > 1 {
            DebugLog.write("높이 재기: 아직 옛 화면(\(Int(size.height)) vs \(Int(probe.height))) → 다시 #\(fitRetries + 1)")
            if fitRetries < 20 {
                fitRetries += 1
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) { [weak self] in self?.fitCompact() }
            }
            return
        }
        fitRetries = 0
        let maxH = (panel.screen?.visibleFrame.height ?? 800) * 0.85
        let h = min(max(ceil(size.height), ui.mini ? 24 : 60), maxH)
        if abs(panel.frame.height - h) > 0.5 {
            DebugLog.write("높이 맞춤 mini=\(ui.mini) compact=\(ui.compact) 폭 \(Int(w)) 잰 높이 \(Int(size.height)) → \(Int(panel.frame.height))에서 \(Int(h))로")
            setHeightKeepingTop(h)
        }
    }

    /// macOS는 창 가장자리를 두 번 누르면 그 변을 화면 끝까지 늘린다(시스템 기본 기능, AppKit `_snapWindowSizeInDirection`).
    /// 크기를 줄이려고 가장자리를 잡다가 두 번 눌리면 창이 화면 아래·옆 끝까지 쭉 늘어난다
    /// (사용자 12/7 「줄일 때 한 번씩 쭉 길어짐」). 이 기능은 끌기 조절이 아닐 때(inLiveResize 아님) 이 함수를 부르므로
    /// 그때는 크기를 그대로 둔다. 가장자리를 끌어 조절하는 것과 앱이 setFrame으로 바꾸는 것은 이 함수와 상관없다.
    func windowWillResize(_ sender: NSWindow, to frameSize: NSSize) -> NSSize {
        if !sender.inLiveResize { DebugLog.write("끌기 아닌 크기 변경 막음(가장자리 두 번 누르기 등) \(Int(frameSize.width))x\(Int(frameSize.height))") }
        return sender.inLiveResize ? frameSize : sender.frame.size
    }

    private var lastLoggedSize = NSSize.zero
    func windowDidResize(_ notification: Notification) {
        guard !panel.inLiveResize else { return }
        let sz = panel.frame.size
        if abs(sz.height - lastLoggedSize.height) > 0.5 || abs(sz.width - lastLoggedSize.width) > 0.5 {
            DebugLog.write("창 크기 \(Int(lastLoggedSize.width))x\(Int(lastLoggedSize.height)) → \(Int(sz.width))x\(Int(sz.height)) (mini=\(ui.mini) compact=\(ui.compact) pet=\(ui.pet))")
            lastLoggedSize = sz
        }
    }

    func windowDidEndLiveResize(_ notification: Notification) {
        DebugLog.write("끌어서 크기 조절 끝 \(Int(panel.frame.width))x\(Int(panel.frame.height))")
        lastLoggedSize = panel.frame.size
        if ui.pet { applyMode(); return }           // 캐릭터는 늘 정사각형
        if fitsContent {
            fitCompactSoon()
        } else {
            expandedHeight = panel.frame.height
            if !testMode { UserDefaults.standard.set(Double(expandedHeight), forKey: "expandedHeight") }
        }
    }

    // MARK: 시험 (--selftest): 진짜 입력처럼 이벤트를 넣어 보고 결과를 찍고 끝냄

    private func selfTest() {
        func post(_ e: NSEvent?) { if let e { NSApp.postEvent(e, atStart: false) } }
        func click(_ pt: NSPoint) {
            for t in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
                post(NSEvent.mouseEvent(with: t, location: pt, modifierFlags: [],
                                        timestamp: ProcessInfo.processInfo.systemUptime,
                                        windowNumber: panel.windowNumber, context: nil,
                                        eventNumber: 0, clickCount: 1, pressure: 1))
            }
        }
        func key(_ ch: String, _ code: UInt16) {
            post(NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: [.command],
                                  timestamp: ProcessInfo.processInfo.systemUptime,
                                  windowNumber: panel.windowNumber, context: nil,
                                  characters: ch, charactersIgnoringModifiers: ch,
                                  isARepeat: false, keyCode: code))
        }
        var out: [String] = []
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0) { [self] in
            // 1) 투명 제목줄 자리(창 위쪽)에 있는 「접기」 단추를 클릭(맨 오른쪽 「−」 바로 왼쪽: 여백 14 + 단추 20 + 간격 7 + 반 10)
            let s = CGFloat(ui.scale)
            let f = panel.frame
            let before = ui.compact
            click(NSPoint(x: f.width - (14 + 20 + 7 + 10) * s, y: f.height - (11 + 9.5) * s))
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { [self] in
                out.append("접기 단추 \(before == ui.compact ? "안 눌림" : "눌림")(compact \(before)→\(ui.compact))")
                ui.compact = before
                // 2) ⌘= 로 키우고 ⌘0 으로 되돌리기
                panel.makeKey()
                let w0 = Int(panel.frame.width)
                key("=", 24)
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) { [self] in
                    out.append("⌘= → 배율 \(ui.scale), 폭 \(w0)→\(Int(panel.frame.width))")
                    key("0", 29)
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) { [self] in
                        out.append("⌘0 → 배율 \(ui.scale), 폭 \(Int(panel.frame.width))")
                        out.append("크기 조절 \(panel.styleMask.contains(.resizable) ? "됨" : "안 됨"), 최소 \(Int(panel.minSize.width))×\(Int(panel.minSize.height)), 최대 폭 \(panel.maxSize.width > 10000 ? "제한 없음" : "\(Int(panel.maxSize.width))"), level \(panel.level.rawValue)")
                        print("selftest: " + out.joined(separator: " / "))
                        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { NSApp.terminate(nil) }
                    }
                }
            }
        }
    }
}

// MARK: - 확인용 그림 (--snapshot <png> [--compact] [--mini] [--pet] [--dark] [--square] [--scale 1.3] [--width 360] [--edit 구역|id] [--new 분류])

@MainActor
func renderSnapshot(to path: String, compact: Bool, mini: Bool = false, pet: Bool = false, phase: Double = 0.6, dark: Bool, scale: Double, width: CGFloat, store: TodoStore,
                    editKey: String? = nil, newIn: String? = nil, square: Bool = false) -> Bool {
    let app = NSApplication.shared
    let appearance = NSAppearance(named: dark ? .darkAqua : .aqua)!
    app.appearance = appearance
    let ui = UIState(persist: false)
    ui.compact = compact
    ui.mini = mini
    ui.scale = scale
    ui.editingKey = editKey     // 「구역|id」 — 그 자리 편집 칸 모양 확인용(윈도우와 비교, docs/DESIGN.md)
    ui.newIn = newIn
    ui.style = square ? "square" : "round"
    let view = Group {
        if pet {
            Buddy(urgent: store.urgent.count, phase: phase)
                .frame(width: Size.pet * CGFloat(scale), height: Size.pet * CGFloat(scale))
                .environment(\.uiScale, CGFloat(scale))
                .environment(\.boxy, square)
        } else {
            RootView(store: store, ui: ui, snapshot: true)
                .frame(width: width * CGFloat(scale))
        }
    }
    .environment(\.colorScheme, dark ? .dark : .light)
    let r = ImageRenderer(content: view)
    r.scale = 2
    var image: CGImage?
    appearance.performAsCurrentDrawingAppearance { image = r.cgImage }
    guard let cg = image,
          let png = NSBitmapImageRep(cgImage: cg).representation(using: .png, properties: [:]) else { return false }
    do {
        try png.write(to: URL(fileURLWithPath: path))
        return true
    } catch {
        return false
    }
}

// MARK: - 하나만 실행 (잠금 파일)

var instanceLockFD: Int32 = -1

/// 이미 다른 클투두이 떠 있으면 false. 잠금은 프로세스가 끝나면(죽어도) 저절로 풀린다.
func takeInstanceLock() -> Bool {
    let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("ClTodo")
    try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
    let fd = open(dir.appendingPathComponent("instance.lock").path, O_CREAT | O_RDWR, 0o644)
    if fd < 0 {
        // 잠금 파일을 못 만들면 실행 중인 앱 목록으로 대신 확인
        let me = getpid()
        return NSRunningApplication.runningApplications(withBundleIdentifier: LoginItem.label)
            .allSatisfy { $0.processIdentifier == me }
    }
    if flock(fd, LOCK_EX | LOCK_NB) != 0 {
        close(fd)
        return false
    }
    instanceLockFD = fd   // 열어 둔 채로 둔다
    return true
}

// MARK: - 시작

let args = CommandLine.arguments
/// 데이터 파일 위치: ① 환경변수 CLTODO_DATA ② 설정 파일 config.json 의 "data" ③ 기본 위치
/// (~/Library/Application Support/ClTodo/todos.json). todo.py·claude_hook.py 도 같은 순서로 찾는다.
enum AppPaths {
    static var supportDir: URL {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("ClTodo")
    }
    static func dataURL() -> URL {
        func expand(_ p: String) -> URL { URL(fileURLWithPath: (p as NSString).expandingTildeInPath) }
        if let e = ProcessInfo.processInfo.environment["CLTODO_DATA"], !e.isEmpty { return expand(e) }
        if let raw = try? Data(contentsOf: supportDir.appendingPathComponent("config.json")),
           let o = (try? JSONSerialization.jsonObject(with: raw)) as? [String: Any],
           let p = o["data"] as? String, !p.isEmpty { return expand(p) }
        return supportDir.appendingPathComponent("todos.json")
    }
    /// 처음 켰을 때: 데이터 파일이 없으면 빈 파일을 만든다(있는 파일은 절대 안 건드림)
    static func createIfMissing(_ url: URL) {
        let fm = FileManager.default
        guard !fm.fileExists(atPath: url.path) else { return }
        try? fm.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        let empty: [String: Any] = ["categories": TodoData.defaultCategories, "items": [Any]()]
        if let raw = try? JSONSerialization.data(withJSONObject: empty, options: [.prettyPrinted]) {
            fm.createFile(atPath: url.path, contents: raw)
        }
    }
}

let dataURL = AppPaths.dataURL()
AppPaths.createIfMissing(dataURL)
let store = TodoStore(url: dataURL)

func argValue(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    return args[i + 1]
}

if let out = argValue("--snapshot") {
    let ok = MainActor.assumeIsolated {
        renderSnapshot(to: out, compact: args.contains("--compact"), mini: args.contains("--mini"), pet: args.contains("--pet"),
                       phase: argValue("--phase").flatMap(Double.init) ?? 0.6, dark: args.contains("--dark"),
                       scale: argValue("--scale").flatMap(Double.init) ?? 1.0,
                       width: CGFloat(argValue("--width").flatMap(Double.init) ?? Double(Size.defaultWidth)),
                       store: store, editKey: argValue("--edit"), newIn: argValue("--new"), square: args.contains("--square"))
    }
    print(ok ? "그림 저장: \(out)" : "그림 실패")
    exit(ok ? 0 : 1)
}

// 시험: 바깥(todo.py) 수정과 위젯 수정이 섞여도 서로 안 지우는지 (--selftest-merge, 시험용 데이터에서만)
if args.contains("--selftest-merge") {
    guard ProcessInfo.processInfo.environment["CLTODO_DATA"] != nil else {
        print("CLTODO_DATA 로 시험용 파일을 지정해야 해요(진짜 데이터 보호)")
        exit(2)
    }
    let todoPy = Bundle.main.bundleURL.deletingLastPathComponent().deletingLastPathComponent()
        .appendingPathComponent("scripts/todo.py").path
    func py(_ a: [String]) {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        p.arguments = [todoPy] + a
        p.standardOutput = FileHandle.nullDevice
        let err = Pipe()
        p.standardError = err
        try? p.run()
        p.waitUntilExit()
        if p.terminationStatus != 0 {
            let msg = String(data: err.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
            print("  (todo.py \(a.joined(separator: " ")) 실패 \(p.terminationStatus): \(msg.trimmingCharacters(in: .whitespacesAndNewlines)))")
        }
    }
    func fileItems() -> [String: TodoItem] {
        let d = (try? Data(contentsOf: store.url)).flatMap { try? JSONDecoder().decode(TodoData.self, from: $0) } ?? TodoData()
        var m: [String: TodoItem] = [:]
        for it in d.items { m[it.id] = it }
        return m
    }
    func mtime() -> Date? {
        (try? FileManager.default.attributesOfItem(atPath: store.url.path))?[.modificationDate] as? Date
    }
    let openItems = store.data.items.filter { !$0.isDone }
    guard openItems.count >= 3 else { print("안 끝난 항목이 3개 이상 있어야 해요"); exit(2) }
    let a = openItems[0], b = openItems[1], c = openItems[2]
    var out: [String] = []

    // ① 바깥에서 A 메모를 고친 직후(위젯은 아직 옛 내용을 들고 있음) 위젯이 B 를 끝냄
    let memoA = "바깥에서 고침 \(Int(Date().timeIntervalSince1970))"
    py(["set", a.id, "memo=\(memoA)"])
    store.setDone(b.id, true)
    var f = fileItems()
    out.append("① 바깥 A 메모 \(f[a.id]?.memo == memoA ? "남음" : "사라짐") · 위젯 B 끝냄 \(f[b.id]?.isDone == true ? "남음" : "사라짐")")

    // ② 편집 펼침을 열었다가 아무것도 안 바꾸고 저장 → 파일을 쓰지 않음
    let t0 = mtime()
    store.apply(c.id, TodoPatch())
    out.append("② 바뀐 칸 없이 저장 → 파일 \(t0 == mtime() ? "안 씀" : "씀")")

    // ③ 위젯이 C 제목만 고쳐도, 그 사이 바깥에서 바꾼 C 상태는 그대로
    py(["set", c.id, "status=기다림"])
    store.apply(c.id, TodoPatch(title: c.title + " (제목만 고침)"))
    f = fileItems()
    out.append("③ C 제목만 고침 → 바깥에서 바꾼 상태 \(f[c.id]?.status == "waiting" ? "유지" : "덮임"), 제목 \(f[c.id]?.title.hasSuffix("(제목만 고침)") == true ? "바뀜" : "안 바뀜")")

    // ④ 동시에 20번씩: 바깥은 A 메모, 위젯은 B 상태
    let loop = Process()
    loop.executableURL = URL(fileURLWithPath: "/bin/zsh")
    loop.arguments = ["-c", "for i in $(seq 1 20); do /usr/bin/python3 '\(todoPy)' set \(a.id) memo=m$i >/dev/null; done"]
    try? loop.run()
    for j in 1...20 {
        store.setStatus(b.id, j % 2 == 0 ? .doing : .waiting)
        usleep(40_000)
    }
    loop.waitUntilExit()
    f = fileItems()
    out.append("④ 동시 20번씩 → A 메모 \(f[a.id]?.memo ?? "?")(m20이어야), B 상태 \(f[b.id]?.status ?? "?")(doing이어야), 항목 수 \(f.count)")
    print("selftest-merge:\n  " + out.joined(separator: "\n  "))
    exit(0)
}

let testMode = args.contains("--selftest")
if !testMode && !takeInstanceLock() {
    // 이미 떠 있다 → 그쪽 위젯을 앞으로 부르고 조용히 끝낸다(정상 종료라 launchd도 다시 안 켠다)
    DistributedNotificationCenter.default().postNotificationName(showNotification, object: nil, userInfo: nil,
                                                                  deliverImmediately: true)
    exit(0)
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let controller = AppController(store: store, testMode: testMode)
app.delegate = controller
app.run()
