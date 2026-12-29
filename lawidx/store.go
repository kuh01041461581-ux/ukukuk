package lawidx

import (
	"bufio"
	"bytes"
	"compress/gzip"
	"fmt"
	"io"
	"strconv"
	"strings"
)

// 저장 형식: 줄 단위 글. L=법령, C=장·절, A=조문, 공백으로 시작하면 조문 내용, T=별표·서식.

func Encode(w io.Writer, sts []Statute) error {
	bw := bufio.NewWriter(w)
	clean := func(s string) string { return strings.NewReplacer("\t", " ", "\n", " ").Replace(s) }
	for _, s := range sts {
		fmt.Fprintf(bw, "L%s\t%s\t%s\t%s\t%s\t%s\t%s\n", clean(s.Base), clean(s.Name), clean(s.Short), clean(s.Type), clean(s.Ministry), s.MST, s.Ef)
		ch := ""
		for _, a := range s.Arts {
			if a.Chap != ch {
				ch = a.Chap
				fmt.Fprintf(bw, "C%s\n", clean(ch))
			}
			fmt.Fprintf(bw, "A%d\t%d\t%s\n", a.No, a.Br, clean(a.Title))
			for _, l := range a.Lines {
				fmt.Fprintf(bw, " %s\n", clean(l))
			}
		}
		for _, t := range s.Tables {
			fmt.Fprintf(bw, "T%s\t%s\t%s\n", t.Kind, clean(t.No), clean(t.Title))
		}
	}
	return bw.Flush()
}

func Decode(data []byte) ([]Statute, error) {
	var out []Statute
	var st *Statute
	chap := ""
	for len(data) > 0 {
		i := bytes.IndexByte(data, '\n')
		var line string
		if i < 0 {
			line, data = string(data), nil
		} else {
			line, data = string(data[:i]), data[i+1:]
		}
		if line == "" {
			continue
		}
		if line[0] != 'L' && st == nil {
			return nil, fmt.Errorf("색인 형식이 아닙니다")
		}
		f := strings.Split(line[1:], "\t")
		switch line[0] {
		case 'L':
			if len(f) < 7 {
				return nil, fmt.Errorf("색인 줄이 깨졌습니다")
			}
			out = append(out, Statute{Base: f[0], Name: f[1], Short: f[2], Type: f[3], Ministry: f[4], MST: f[5], Ef: f[6]})
			st, chap = &out[len(out)-1], ""
		case 'C':
			chap = line[1:]
		case 'A':
			if len(f) < 3 {
				continue
			}
			a := Article{Title: f[2], Chap: chap}
			a.No, _ = strconv.Atoi(f[0])
			a.Br, _ = strconv.Atoi(f[1])
			st.Arts = append(st.Arts, a)
		case ' ':
			if n := len(st.Arts); n > 0 {
				st.Arts[n-1].Lines = append(st.Arts[n-1].Lines, line[1:])
			}
		case 'T':
			if len(f) >= 3 {
				st.Tables = append(st.Tables, Table{f[0], f[1], f[2]})
			}
		}
	}
	return out, nil
}

func Pack(sts []Statute) ([]byte, error) {
	var b bytes.Buffer
	z, _ := gzip.NewWriterLevel(&b, gzip.BestCompression)
	if err := Encode(z, sts); err != nil {
		return nil, err
	}
	if err := z.Close(); err != nil {
		return nil, err
	}
	return b.Bytes(), nil
}

func Unpack(b []byte) ([]Statute, error) {
	z, err := gzip.NewReader(bytes.NewReader(b))
	if err != nil {
		return nil, err
	}
	raw, err := io.ReadAll(z)
	if err != nil {
		return nil, err
	}
	return Decode(raw)
}
