/** Binary min-heap of (priority, id) pairs in growable typed arrays. */
export class MinHeap {
  private keys = new Float64Array(1024);
  private ids = new Float64Array(1024);
  size = 0;

  push(key: number, id: number): void {
    if (this.size === this.keys.length) {
      const k = new Float64Array(this.size * 2);
      k.set(this.keys);
      this.keys = k;
      const i = new Float64Array(this.size * 2);
      i.set(this.ids);
      this.ids = i;
    }
    let pos = this.size++;
    while (pos > 0) {
      const parent = (pos - 1) >> 1;
      if (this.keys[parent] <= key) break;
      this.keys[pos] = this.keys[parent];
      this.ids[pos] = this.ids[parent];
      pos = parent;
    }
    this.keys[pos] = key;
    this.ids[pos] = id;
  }

  /** Smallest key; only valid when size > 0. */
  peekKey(): number {
    return this.keys[0];
  }

  /** Removes the minimum and returns its id (read its key with peekKey() first). */
  pop(): number {
    const top = this.ids[0];
    const lastKey = this.keys[--this.size];
    const lastId = this.ids[this.size];
    let pos = 0;
    const n = this.size;
    while (true) {
      let child = 2 * pos + 1;
      if (child >= n) break;
      if (child + 1 < n && this.keys[child + 1] < this.keys[child]) child++;
      if (this.keys[child] >= lastKey) break;
      this.keys[pos] = this.keys[child];
      this.ids[pos] = this.ids[child];
      pos = child;
    }
    this.keys[pos] = lastKey;
    this.ids[pos] = lastId;
    return top;
  }
}
