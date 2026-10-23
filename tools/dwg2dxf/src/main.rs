//! lajecad-dwg2dxf entrada.dwg saida.dxf
//!
//! Sai com código 1 e a mensagem em stderr quando o DWG não pode ser lido.

use acadrust::{DwgReader, DxfWriter};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 {
        eprintln!("uso: lajecad-dwg2dxf entrada.dwg saida.dxf");
        std::process::exit(2);
    }
    let resultado = DwgReader::from_file(&args[1])
        .and_then(|mut leitor| leitor.read())
        .and_then(|doc| DxfWriter::new(&doc).write_to_file(&args[2]));
    if let Err(erro) = resultado {
        eprintln!("erro: {erro}");
        std::process::exit(1);
    }
}
