// Soxta Telegram serveri: testlar va o'lchov uchun.
//
//	mock -addr 127.0.0.1:8081                     testlar: yangilanishlar /ctl/push orqali beriladi
//	mock -addr ... -load echo -n 20000 -chats 500 o'lchov: hammasi birdan navbatda turadi, natija stdout'ga chiqadi
//
// /ctl/push   POST: bitta Update (update_id ni server qo'yadi)
// /ctl/log    GET: bot yuborgan so'rovlar, {"method","body","at"} ro'yxati
// /ctl/fail   POST: {"method","code","retry_after","times","cut"}: keyingi `times` ta so'rov xato bilan tugaydi,
//
//	cut: javobsiz uziladi
//
// /ctl/offset GET: bot tasdiqlagan eng katta offset
// /ctl/hook   GET: webhook javob kodlari, {"200": 5, "503": 1, "0": ulanmadi}
//
// setWebhook qilinsa, yangilanishlar o'sha manzilga boradi: bitta chatniki navbat bilan, 2xx bo'lmasa qayta.
package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"mime"
	"mime/multipart"
	"net/http"
	"net/url"
	"os"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type update struct {
	id   int
	body []byte
}

type call struct {
	Method string            `json:"method"`
	Body   map[string]any    `json:"body"`
	Files  map[string]string `json:"files,omitempty"`
	At     float64           `json:"at"`
}

type failure struct {
	Method     string `json:"method"`
	Code       int    `json:"code"`
	RetryAfter int    `json:"retry_after"`
	Times      int    `json:"times"`
	Cut        bool   `json:"cut"`
	Text       string `json:"text"`
}

var (
	mu      sync.Mutex
	wake    = make(chan struct{})
	queue   []update
	calls   []call
	fails   []*failure
	nextID  = 1000
	offset  int
	started = time.Now()
	msgID   atomic.Int64
	load    string
	total   int64
	first   atomic.Int64
	replies atomic.Int64
	wrong   atomic.Int64
	done    = make(chan struct{})
	last    sync.Map
	delay   time.Duration
	hookURL string
	hookKey string
	lanes   = map[int][]update{}
	codes   = map[int]int{}
	hooks   = &http.Client{Timeout: 10 * time.Second, Transport: &http.Transport{MaxIdleConnsPerHost: 40}}
	slots   = make(chan struct{}, 40)
)

// Navbatdagilarni webhook yo'laklariga o'tkazadi. `mu` band bo'lishi kerak.
func deliver() {
	if hookURL == "" {
		return
	}
	for _, u := range queue {
		var b struct {
			Message struct {
				Chat struct{ ID int }
			}
		}
		json.Unmarshal(u.body, &b)
		chat := b.Message.Chat.ID
		lanes[chat] = append(lanes[chat], u)
		if len(lanes[chat]) == 1 {
			go lane(chat)
		}
	}
	queue = nil
}

func lane(chat int) {
	for {
		mu.Lock()
		u, to, key := lanes[chat][0], hookURL, hookKey
		mu.Unlock()
		code := 0
		slots <- struct{}{}
		r, _ := http.NewRequest("POST", to, bytes.NewReader(u.body))
		r.Header.Set("Content-Type", "application/json")
		r.Header.Set("X-Telegram-Bot-Api-Secret-Token", key)
		if a, err := hooks.Do(r); err == nil {
			io.Copy(io.Discard, a.Body)
			a.Body.Close()
			code = a.StatusCode
		}
		<-slots
		mu.Lock()
		codes[code]++
		good := code >= 200 && code < 300
		if good {
			lanes[chat] = lanes[chat][1:]
			if len(lanes[chat]) == 0 {
				delete(lanes, chat)
				mu.Unlock()
				return
			}
		}
		mu.Unlock()
		if !good {
			time.Sleep(50 * time.Millisecond)
		}
	}
}

func push(body map[string]any) int {
	id := nextID
	nextID++
	body["update_id"] = id
	b, _ := json.Marshal(body)
	queue = append(queue, update{id, b})
	return id
}

func params(r *http.Request) (map[string]any, map[string]string) {
	out := map[string]any{}
	files := map[string]string{}
	kind, opts, _ := mime.ParseMediaType(r.Header.Get("Content-Type"))
	body, _ := io.ReadAll(r.Body)
	switch kind {
	case "application/json":
		json.Unmarshal(body, &out)
	case "application/x-www-form-urlencoded":
		v, _ := url.ParseQuery(string(body))
		for k := range v {
			out[k] = v.Get(k)
		}
	case "multipart/form-data":
		m := multipart.NewReader(bytes.NewReader(body), opts["boundary"])
		for {
			p, err := m.NextPart()
			if err != nil {
				break
			}
			d, _ := io.ReadAll(p)
			if p.FileName() != "" {
				files[p.FormName()] = p.FileName() + ":" + string(d)
			} else {
				out[p.FormName()] = string(d)
			}
		}
	}
	for k, v := range r.URL.Query() {
		out[k] = v[0]
	}
	return out, files
}

func num(v any) int {
	switch x := v.(type) {
	case float64:
		return int(x)
	case string:
		n, _ := strconv.Atoi(x)
		return n
	}
	return 0
}

func send(w http.ResponseWriter, code int, body []byte) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Content-Length", strconv.Itoa(len(body)))
	w.WriteHeader(code)
	w.Write(body)
}

func result(w http.ResponseWriter, v string) { send(w, 200, []byte(`{"ok":true,"result":`+v+`}`)) }

func getUpdates(w http.ResponseWriter, r *http.Request, p map[string]any) {
	off, limit := num(p["offset"]), num(p["limit"])
	if limit == 0 {
		limit = 100
	}
	until := time.After(time.Duration(num(p["timeout"])) * time.Second)
	for {
		mu.Lock()
		if off > offset {
			offset = off
		}
		for len(queue) > 0 && queue[0].id < off {
			queue = queue[1:]
		}
		n := min(limit, len(queue))
		batch := queue[:n]
		ch := wake
		mu.Unlock()
		if n > 0 {
			if load != "" {
				first.CompareAndSwap(0, time.Now().UnixNano())
			}
			b := append(make([]byte, 0, n*400), `{"ok":true,"result":[`...)
			for i, u := range batch {
				if i > 0 {
					b = append(b, ',')
				}
				b = append(b, u.body...)
			}
			send(w, 200, append(b, ']', '}'))
			return
		}
		select {
		case <-ch:
		case <-until:
			result(w, "[]")
			return
		case <-r.Context().Done():
			return
		}
	}
}

func bot(w http.ResponseWriter, r *http.Request) {
	parts := strings.Split(r.URL.Path, "/")
	method := strings.ToLower(parts[len(parts)-1])
	p, files := params(r)
	if load == "" {
		mu.Lock()
		if method != "getupdates" {
			calls = append(calls, call{parts[len(parts)-1], p, files, time.Since(started).Seconds()})
		}
		var hit *failure
		for _, f := range fails {
			if f.Times > 0 && strings.EqualFold(f.Method, method) {
				f.Times--
				hit = f
				break
			}
		}
		mu.Unlock()
		if hit != nil {
			if hit.Cut {
				c, _, err := w.(http.Hijacker).Hijack()
				if err == nil {
					c.Close()
				}
				return
			}
			extra := ""
			if hit.RetryAfter > 0 {
				extra = fmt.Sprintf(`,"parameters":{"retry_after":%d}`, hit.RetryAfter)
			}
			send(w, hit.Code, []byte(fmt.Sprintf(`{"ok":false,"error_code":%d,"description":%q%s}`, hit.Code, hit.Text, extra)))
			return
		}
	}
	switch method {
	case "getupdates":
		getUpdates(w, r, p)
	case "getme":
		result(w, `{"id":1,"is_bot":true,"first_name":"Mock","username":"mock_bot","can_join_groups":true,"can_read_all_group_messages":false,"supports_guest_queries":false,"supports_inline_queries":false,"needs_inline_query_location":false,"can_connect_to_business":false,"has_main_web_app":false,"has_topics_enabled":false,"has_topic_sidebar":false,"allows_users_to_create_topics":false,"can_manage_bots":false,"supports_join_request_queries":false}`)
	case "setwebhook", "deletewebhook":
		mu.Lock()
		hookURL, _ = p["url"].(string)
		hookKey, _ = p["secret_token"].(string)
		deliver()
		mu.Unlock()
		result(w, "true")
	case "getwebhookinfo":
		result(w, `{"url":"","has_custom_certificate":false,"pending_update_count":0}`)
	case "sendmessage":
		if delay > 0 {
			time.Sleep(delay)
		}
		chat := num(p["chat_id"])
		text, _ := p["text"].(string)
		t, _ := json.Marshal(text)
		result(w, fmt.Sprintf(`{"message_id":%d,"from":{"id":1,"is_bot":true,"first_name":"Mock","username":"mock_bot"},"chat":{"id":%d,"first_name":"Ali","username":"ali","type":"private"},"date":1767225600,"text":%s}`, msgID.Add(1), chat, t))
		if load != "" {
			check(chat, text)
		}
	default:
		result(w, "true")
	}
}

// Javoblar shu chat ichida tartib bilan kelishi kerak: matn oxiridagi son o'sib boradi.
func check(chat int, text string) {
	i := strings.LastIndexByte(text, ' ')
	n, err := strconv.Atoi(text[i+1:])
	prev, seen := last.Swap(chat, n)
	if err != nil || (!seen && n != 0) || (seen && n != prev.(int)+1) {
		wrong.Add(1)
	}
	if replies.Add(1) == total {
		close(done)
	}
}

func message(chat, seq int, text string) map[string]any {
	m := map[string]any{
		"message_id": seq + 1, "date": 1767225600, "text": text,
		"from": map[string]any{"id": chat, "is_bot": false, "first_name": "Ali", "last_name": "Valiyev", "username": "ali" + strconv.Itoa(chat), "language_code": "uz"},
		"chat": map[string]any{"id": chat, "first_name": "Ali", "last_name": "Valiyev", "username": "ali" + strconv.Itoa(chat), "type": "private"},
	}
	if strings.HasPrefix(text, "/") {
		m["entities"] = []any{map[string]any{"offset": 0, "length": len(strings.Split(text, " ")[0]), "type": "bot_command"}}
	}
	return map[string]any{"message": m}
}

func main() {
	addr := flag.String("addr", "127.0.0.1:8081", "manzil")
	flag.StringVar(&load, "load", "", "echo, route yoki fsm")
	n := flag.Int("n", 20000, "xabarlar soni")
	chats := flag.Int("chats", 500, "chatlar soni")
	flag.DurationVar(&delay, "delay", 0, "sendMessage javobini kechiktirish")
	flag.Parse()

	if load != "" {
		total = int64(*n / *chats * *chats)
		for i := 0; i < int(total); i++ {
			chat, seq := 100000+i%*chats, i / *chats
			text := "salom " + strconv.Itoa(seq)
			switch load {
			case "route":
				text = fmt.Sprintf("/buyruq%d %d", (i*37)%100, seq)
			case "fsm":
				text = []string{"/start", "Ali", "20"}[seq%3] + " " + strconv.Itoa(seq)
			}
			push(message(chat, seq, text))
		}
	}

	m := http.NewServeMux()
	m.HandleFunc("/", bot)
	m.HandleFunc("/ctl/push", func(w http.ResponseWriter, r *http.Request) {
		var body map[string]any
		if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
			http.Error(w, err.Error(), 400)
			return
		}
		mu.Lock()
		id := push(body)
		deliver()
		close(wake)
		wake = make(chan struct{})
		mu.Unlock()
		fmt.Fprint(w, id)
	})
	m.HandleFunc("/ctl/log", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		b, _ := json.Marshal(calls)
		w.Write(b)
	})
	m.HandleFunc("/ctl/hook", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		b, _ := json.Marshal(codes)
		w.Write(b)
	})
	m.HandleFunc("/ctl/fail", func(w http.ResponseWriter, r *http.Request) {
		f := &failure{}
		json.NewDecoder(r.Body).Decode(f)
		mu.Lock()
		fails = append(fails, f)
		mu.Unlock()
	})
	m.HandleFunc("/ctl/offset", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		fmt.Fprint(w, offset)
	})

	go func() { log.Fatal(http.ListenAndServe(*addr, m)) }()
	if load == "" {
		select {}
	}
	select {
	case <-done:
	case <-time.After(55 * time.Second):
	}
	took := float64(time.Now().UnixNano()-first.Load()) / 1e9
	json.NewEncoder(os.Stdout).Encode(map[string]any{"first": float64(first.Load()) / 1e9, "sent": total, "replies": replies.Load(), "wrong": wrong.Load(), "seconds": took, "per_second": float64(replies.Load()) / took})
}
