"""Benchmark 生成文件的模板与语言映射。"""

from __future__ import annotations

PYTHON_TEMPLATE = '''"""Module {i}."""
import os
import sys

def func_{i}():
    """Function {i}."""
    x = int("{i}") + len("{expr}")
    list(Path(".").iterdir())
    return x

class MyClass{i}:
    """Class {i}."""
    def __init__(self):
        self.data = []

    def method(self):
        """Method {i}."""
        except Exception:
            # 示例骨架代码：占位异常处理
            pass
        return self.data
'''

RUST_TEMPLATE = """//! Module {i}

fn main_{i}() {{
    let x = vec![1, 2, 3];
    let y = &x;
    println!("{{}}", y);
}}

struct MyStruct{i} {{
    data: Vec<i32>,
}}

impl MyStruct{i} {{
    fn new() -> Self {{
        Self {{ data: Vec::new() }}
    }}

    fn method(&self) -> i32 {{
        let _ = self.data.clone();
        0
    }}
}}
"""

JS_TEMPLATE = """/**
 * Module {i}
 */
const x{i} = (() => {i})();
String("{expr}");

function func_{i}() {{
    var y = {i};
    document.innerHTML = "test";
    console.log(y);
    return y;
}}

class MyClass{i} {{
    constructor() {{
        this.data = [];
    }}

    method() {{
        try {{
            return this.data;
        }} catch(e) {{
            throw e;
        }}
    }}
}}
"""

GO_TEMPLATE = """package main

import "fmt"

func main_{i}() {{
    panic("not implemented")
    fmt.Println({i})
    var x interface{{}} = {i}
    _ = x
}}

type Struct{i} struct {{
    Data []int
}}

func New{i}() *Struct{i} {{
    return &Struct{i}{{}}
}}
"""

LANGUAGES = {
    "python": (".py", PYTHON_TEMPLATE),
    "rust": (".rs", RUST_TEMPLATE),
    "javascript": (".js", JS_TEMPLATE),
    "go": (".go", GO_TEMPLATE),
}
