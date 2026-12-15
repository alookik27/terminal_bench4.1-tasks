#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef uint8_t byte;
static byte rol(byte x, unsigned n) {
    return (x << n) | (x >> (8-n));
}

enum {
    END=0, INDEX=17, LOAD=4, ADD=13, XOR=1, ROT=22, MIX=6, SKIP=9,
    SALT=19, MUL=2, SWAP=15, STEP=7, FEED=11, STORE=23, SUB=5,
    ROR=14, MASK=3, DOUBLE=18, FLIP=8, OFFSET=21, ACC=12,
    FOLD=16, SHIFT=10, CHAIN=20, TAP=24, BRANCH=25, BLEND=26, ROUND=27
};
static const byte programs[3][40] = {
    {TAP,3, INDEX, LOAD, XOR, ROT, SKIP, SALT, ADD, FEED, STORE, BRANCH,4,3, BLEND,7,29, ROUND,2, STEP, END},
    {TAP,5, OFFSET, INDEX, LOAD, ADD, MUL, MASK, SKIP, FLIP, ROR, SWAP,
     ACC, STORE, CHAIN, BRANCH,8,3, BLEND,3,83, ROUND,3, STEP, END},
    {TAP,7, CHAIN, INDEX, LOAD, SUB, FOLD, SKIP, DOUBLE, MIX, SHIFT, ROT,
     FEED, SWAP, STORE, ACC, BRANCH,16,3, BLEND,1,151, ROUND,4, STEP, END}
};

typedef struct {
    byte ring[1024], recent[16], table[256], phase, feedback;
    unsigned used, cursor, average;
} Context;

static void transform(byte *data, unsigned len, unsigned version, Context *ctx) {
    byte s[256], r[8] = {0, len, len>>8, 0, 0, 0x63, version*37, 0};
    for (unsigned i=0; i<256; ++i)
        s[i] = (i*197u + len + version*53u) ^ rol(i,3);
    for (unsigned i=0; i<len; ++i) {
        r[0] = data[i];
        r[7] = i;
        const byte *pc = programs[version-1];
        for (;;) {
            switch (*pc++) {
            case TAP: {
                unsigned stride = *pc++;
                if (ctx) {
                    byte slot = r[7]*stride + ctx->phase;
                    r[0] ^= ctx->table[slot] + ctx->feedback;
                    r[6] += ctx->phase;
                }
                break;
            }
            case BRANCH: {
                unsigned mask=*pc++, skip=*pc++;
                if (!ctx || (r[0]&mask)) pc += skip;
                break;
            }
            case BLEND: {
                unsigned bits=*pc++, salt=*pc++;
                r[0] = rol(r[0]+ctx->feedback,bits) ^ salt;
                r[5] ^= ctx->table[r[0]];
                break;
            }
            case ROUND: {
                unsigned rounds=*pc++;
                if (ctx) {
                    for (unsigned j=0; j<rounds; ++j) {
                        byte k=ctx->phase+r[0]+j;
                        ctx->feedback = rol(ctx->feedback+ctx->table[k]+r[5],3);
                        ctx->table[k] ^= r[6]+ctx->feedback;
                        r[0] += ctx->feedback;
                    }
                    ctx->phase += 1+r[0];
                }
                break;
            }
            case INDEX: r[3] = (r[1]+r[7]) ^ r[6]; break;
            case LOAD: r[4] = s[r[3]]; break;
            case ADD: r[0] += r[2]+r[4]; break;
            case XOR: r[0] ^= r[4]^r[5]; break;
            case ROT: r[0] = rol(r[0],3); break;
            case MIX: r[0] ^= rol(r[6]+r[4],2); break;
            case SKIP: pc += r[0]&1; break;
            case SALT: r[0] ^= 0xb7; break;
            case MUL: r[0] *= 181; break;
            case SWAP: s[r[3]] = s[r[5]]; s[r[5]] = r[4]; break;
            case STEP: r[1] += r[0]+17; r[2] ^= rol(r[1],1); break;
            case FEED: r[5] = rol(r[5]^r[0],5)+r[7]; break;
            case STORE: s[r[3]] += r[0]^r[6]; break;
            case SUB: r[0] -= r[4]+r[5]; break;
            case ROR: r[0] = rol(r[0],6); break;
            case MASK: r[0] ^= r[6]&0xad; break;
            case DOUBLE: r[0] += r[0]+1; break;
            case FLIP: r[0] ^= 255; break;
            case OFFSET: r[1] ^= r[2]+r[5]; break;
            case ACC: r[5] += r[0]+r[4]; break;
            case FOLD: r[0] ^= r[0]>>4; break;
            case SHIFT: r[0] += rol(r[2],4); break;
            case CHAIN: r[6] = rol(r[6]+r[5],3)^r[1]; break;
            case END: data[i] = r[0]; goto next;
            }
        }
        next: ;
    }
}

static uint16_t crc16(const byte *p, unsigned n) {
    uint16_t crc=0x73ab;
    while (n--) {
        crc ^= *p++;
        for (unsigned j=0;j<8;++j)
            crc=(crc>>1)^((crc&1)?0xd6a3u:0);
    }
    return crc^0x5c91;
}

int convert(byte *buf, size_t n) {
    if (n<10 || memcmp(buf,"VMC!",4)) return 1;
    uint16_t h = 0x9d37;
    for (unsigned i=0; i<6; ++i) {
        h = (h^buf[i])*0x193du;
        h = ((uint32_t)h<<5) | (h>>11);
    }
    if (h != (buf[8]*256u+buf[9])) return 2;
    unsigned v=buf[4], flags=buf[5], len=buf[6]*256u+buf[7];
    if (v<1 || v>3 || flags>1) return 3;
    if (len+10 != n) return 4;
    byte *p = buf+10;
    transform(p,len,v,NULL);
    if (flags) {
        uint16_t crc = crc16(p,len);
        p[len] = crc;
        p[len+1] = crc>>8;
    }
    return 0;
}

// Framed telemetry. Decode into a scratch context so a late error is atomic.
enum { INPUT_LIMIT=65545, OUTPUT_LIMIT=262144, BLOCK=4096 };
typedef struct { const byte *p; unsigned pos, end; } Reader;

static unsigned take(Reader *r, unsigned n) {
    if (r->pos+n > r->end) { r->pos=r->end+1; return 0; }
    unsigned v=0;
    for (unsigned i=0;i<n;i++,r->pos++)
        v |= ((r->p[r->pos/8] >> (r->pos%8)) & 1u) << i;
    return v;
}

static byte previous(const Context *c, unsigned distance) {
    return c->ring[(c->cursor-distance)&1023u];
}

static void remember(Context *c, byte x) {
    unsigned delta=(byte)(x-previous(c,1));
    unsigned magnitude=delta<128 ? delta : 256-delta;
    c->average += magnitude - ((c->average+7)>>3);
    unsigned i=0;
    while (i<15 && c->recent[i]!=x) ++i;
    memmove(c->recent+1,c->recent,i);
    c->recent[0]=x;
    c->ring[c->cursor]=x;
    c->cursor=(c->cursor+1)&1023u;
    if (c->used<1024) ++c->used;
}

// LSB-first prefix codes. Each token expands to at least one byte.
static int unpack(Context *c, Reader *r, byte *out, unsigned n) {
    unsigned i=0;
    while (i<n) {
        unsigned kind=0, count=1, dist=0, width=0;
        while (kind<6 && take(r,1)) ++kind;
        switch (kind) {
        case 0: break; // literal
        case 1: break; // recent symbol
        case 2:
            width=2+take(r,2);
            count=1+take(r,3);
            break;
        case 3:
            dist=1+take(r,10);
            count=3+take(r,5);
            if (dist>c->used) return 6;
            break;
        case 4:
            count=2+take(r,6);
            if (!c->used) return 6;
            break;
        case 5: count=1+take(r,4); break;
        case 6:
            dist=1+take(r,5);
            count=1+take(r,4);
            if (dist>c->used) return 6;
            break;
        }
        if (count>n-i) return 6;
        while (count--) {
            byte x=0;
            switch (kind) {
            case 0: x=take(r,8); break;
            case 1: x=c->recent[take(r,4)]; break;
            case 2: {
                unsigned z=take(r,width);
                x=2*previous(c,1)-previous(c,2)+(int)(z>>1)-(int)(z&1)*(int)z;
                break;
            }
            case 3: x=previous(c,dist); break;
            case 4: x=previous(c,1); break;
            case 5: {
                unsigned k=0, q=0;
                while (k<7 && (8u<<k)<c->average) ++k;
                while (q<15 && take(r,1)) ++q;
                unsigned z=q==15 ? take(r,8) : (q<<k)+take(r,k);
                x=previous(c,1)+(int)(z>>1)-(int)(z&1)*(int)z;
                break;
            }
            case 6:
                x=previous(c,dist);
                if (take(r,1)) x ^= take(r,8);
                break;
            }
            if (r->pos>r->end) return 6;
            remember(c,x);
            out[i++]=x;
        }
    }
    if (r->pos>r->end || r->end-r->pos>=8) return 6;
    return take(r,r->end-r->pos) ? 6 : 0;
}

typedef struct {
    Context live[4], saved[4];
    byte valid[4], seq[4];
    unsigned written;
} Stream;

static unsigned be16(const byte *p) { return p[0]*256u+p[1]; }

static int frame(Stream *s, const byte *p, unsigned size, byte *out) {
    if (size<8) return 1;
    if (crc16(p,size-2)!=be16(p+size-2)) return 2;
    unsigned ch=p[0]&3, v=p[0]>>4, flags=p[1], n=be16(p+3);
    if (v<1 || v>3 || (p[0]&12) || flags>63 || (flags&6)==6) return 3;
    if (n>BLOCK || (!(flags&1) && size!=8+n)) return 4;
    if (!(flags&2) && p[2]!=s->seq[ch]) return 5;
    Context c=s->live[ch];
    if (flags&2) memset(&c,0,sizeof c);
    if (flags&4) {
        if (!s->valid[ch]) return 5;
        c=s->saved[ch];
    }
    byte data[BLOCK];
    if (flags&1) {
        Reader r={p+6,0,(size-8)*8};
        if (unpack(&c,&r,data,n)) return 6;
    } else {
        for (unsigned i=0;i<n;++i) remember(&c,data[i]=p[6+i]);
    }
    transform(data,n,v,&c);
    uint16_t tag=crc16(data,n);
    if ((flags&16) && (byte)tag!=p[5]) return 7;
    if (s->written+n+6>OUTPUT_LIMIT) return 8;
    if (flags&2) s->valid[ch]=0;
    if (flags&8) { s->saved[ch]=c; s->valid[ch]=1; }
    if (!(flags&32)) s->live[ch]=c;
    s->seq[ch]=p[2]+1;
    byte *q=out+s->written;
    q[0]=ch; q[1]=p[2]; q[2]=n>>8; q[3]=n;
    memcpy(q+4,data,n);
    q[n+4]=tag; q[n+5]=tag>>8;
    s->written+=n+6;
    return 0;
}

int run(byte *buf, size_t n, byte *out, unsigned *written) {
    *written=0;
    if (n<4 || memcmp(buf,"VMS!",4)) {
        int rc=convert(buf,n);
        if (!rc) {
            *written=n-10+2*buf[5];
            memcpy(out,buf+10,*written);
        }
        return rc;
    }
    if (n>INPUT_LIMIT) return 4;
    Stream s={0};
    byte packet[INPUT_LIMIT];
    unsigned count=0, escape=0;
    int first=0;
    for (size_t i=4;i<n;++i) {
        byte x=buf[i];
        if (x==0x7e) {
            int rc=escape ? 1 : count ? frame(&s,packet,count,out) : 0;
            if (!first) first=rc;
            count=escape=0;
            if (rc==8) break;
        } else if (escape) {
            packet[count++]=x^32;
            escape=0;
        } else if (x==0x7d) escape=1;
        else packet[count++]=x;
    }
    *written=s.written;
    return first ? first : (count || escape) ? 4 : 0;
}

int main(void) {
    static byte buf[INPUT_LIMIT+2], out[OUTPUT_LIMIT];
    unsigned written;
    size_t n=fread(buf,1,INPUT_LIMIT+1,stdin);
    int rc=run(buf,n,out,&written);
    fwrite(out,1,written,stdout);
    return rc;
}
